import os
import ast
import threading
from pathlib import Path
from typing import List, Optional, Tuple, Dict, Any
from langchain_core.tools import tool

_workspace_build_locks: Dict[str, threading.Lock] = {}
_locks_mutex = threading.Lock()

def _get_workspace_build_lock(project_id: str) -> threading.Lock:
    with _locks_mutex:
        if project_id not in _workspace_build_locks:
            _workspace_build_locks[project_id] = threading.Lock()
        return _workspace_build_locks[project_id]

def create_workspace_tools(workspace_path: str):
    base_dir = Path(workspace_path).resolve()
    project_id = base_dir.name
    
    def _resolve_safe_path(rel_path: str) -> Path:
        target = (base_dir / rel_path).resolve()
        if not target.is_relative_to(base_dir):
            raise ValueError(f"Access denied: Path '{rel_path}' is outside workspace.")
        return target

    @tool
    def list_files(directory: str = "") -> str:
        """Lists files and folders inside the project workspace.
        `directory` is relative to workspace root (defaults to root)."""
        try:
            target_dir = _resolve_safe_path(directory)
            if not target_dir.exists() or not target_dir.is_dir():
                return f"Directory '{directory}' does not exist."
            
            ignored_names = {
                "__pycache__", ".venv", "venv", ".git", ".pytest_cache", "sandbox.log",
                "node_modules", ".vite", "dist", ".next", "build", ".turbo", ".cache",
                "package-lock.json", "yarn.lock", "pnpm-lock.yaml"
            }
            results: List[str] = []
            
            for root, dirs, files in os.walk(target_dir):
                dirs[:] = [d for d in dirs if d not in ignored_names and not d.startswith(".")]
                rel_root = os.path.relpath(root, base_dir)
                prefix = "" if rel_root == "." else f"{rel_root}/"
                for f in sorted(files):
                    if f in ignored_names or f.startswith(".") or f.endswith(".pyc"):
                        continue
                    results.append(f"{prefix}{f}")
            
            if not results:
                return "Workspace is empty."
            return "Workspace files:\n" + "\n".join(f"- {r}" for r in results)
        except Exception as e:
            return f"Error listing files: {str(e)}"

    @tool
    def read_file(file_path: str) -> str:
        """Reads the content of a file in the workspace.
        `file_path` is relative to workspace root (e.g. 'app/page.py')."""
        try:
            target = _resolve_safe_path(file_path)
            if not target.exists():
                return f"Error: File '{file_path}' does not exist."
            if not target.is_file():
                return f"Error: '{file_path}' is a directory, not a file."
            
            content = target.read_text(encoding="utf-8")
            lines = content.splitlines()
            numbered = [f"{i+1:4d} | {line}" for i, line in enumerate(lines)]
            return f"Content of {file_path} ({len(lines)} lines):\n" + "\n".join(numbered)
        except Exception as e:
            return f"Error reading file '{file_path}': {str(e)}"

    def _rebuild_spa() -> Optional[str]:
        lock = _get_workspace_build_lock(project_id)
        with lock:
            try:
                from backend.trivia.sandbox.manager import sandbox_manager
                if sandbox_manager._is_docker_available() and sandbox_manager.is_sandbox_running(project_id):
                    code, out, err = sandbox_manager.exec_in_sandbox(
                        project_id,
                        ["npm", "run", "build"],
                        workdir="/workspace",
                        timeout=45
                    )
                    if code != 0:
                        clean_err = (err or out or "").strip()
                        if len(clean_err) > 800:
                            clean_err = clean_err[-800:]
                        return f"Vite build failed (exit code {code}):\n{clean_err}"
                else:
                    import shutil, subprocess
                    if (base_dir / "package.json").exists() and shutil.which("npm"):
                        res = subprocess.run(["npm", "run", "build"], cwd=str(base_dir), capture_output=True, text=True, timeout=30)
                        if res.returncode != 0:
                            clean_err = (res.stderr or res.stdout or "").strip()
                            if len(clean_err) > 800:
                                clean_err = clean_err[-800:]
                            return f"Vite build failed (exit code {res.returncode}):\n{clean_err}"
            except Exception as err:
                import logging
                logging.getLogger("trivia.agent").warning(f"Auto-rebuild SPA error: {err}")
                return f"React Vite build error: {err}"
            return None

    @tool
    def write_file(file_path: str, content: str) -> str:
        """Writes or overwrites content to a file in the workspace.
        Automatically creates all missing parent directories/folders (e.g. 'src/components/Navbar.tsx' automatically creates 'src/components').
        `file_path` is relative to workspace root (e.g. 'src/App.tsx', 'src/components/Hero.tsx', 'src/index.css')."""
        try:
            target = _resolve_safe_path(file_path)
            
            # Syntax validation for Python files only
            if file_path.endswith(".py"):
                try:
                    ast.parse(content)
                except SyntaxError as syn_err:
                    return (
                        f"Validation Error: Python syntax error in '{file_path}' at line {syn_err.lineno}: "
                        f"{syn_err.msg}. File was NOT saved. Please correct the syntax."
                    )

            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
            return f"Successfully saved '{file_path}'."
        except Exception as e:
            return f"Error writing file '{file_path}': {str(e)}"

    @tool
    def edit_file(file_path: str, search_block: str, replace_block: str) -> str:
        """Surgically replaces a specific block of text in an existing file.
        `file_path`: relative path (e.g. 'src/App.tsx', 'src/components/Header.tsx').
        `search_block`: exact existing lines of code to replace.
        `replace_block`: new replacement code."""
        try:
            target = _resolve_safe_path(file_path)
            if not target.exists():
                return f"Error: File '{file_path}' does not exist."
            
            content = target.read_text(encoding="utf-8")
            if search_block not in content:
                return (
                    f"Error: Could not find `search_block` in '{file_path}'. "
                    f"Make sure exact whitespace and line breaks match. You can read the file first."
                )
            
            count = content.count(search_block)
            if count > 1:
                return (
                    f"Error: `search_block` matched {count} times in '{file_path}'. "
                    f"Include more surrounding context lines so the target is unique."
                )

            new_content = content.replace(search_block, replace_block, 1)
            
            # Validate Python syntax if .py
            if file_path.endswith(".py"):
                try:
                    ast.parse(new_content)
                except SyntaxError as syn_err:
                    return (
                        f"Validation Error: Python syntax error after edit in '{file_path}' at line {syn_err.lineno}: "
                        f"{syn_err.msg}. File was NOT modified. Please check your replacement."
                    )

            target.write_text(new_content, encoding="utf-8")
            return f"Successfully updated '{file_path}'."
        except Exception as e:
            return f"Error editing file '{file_path}': {str(e)}"

    @tool
    def delete_file(file_path: str) -> str:
        """Deletes a file from the workspace. Cannot delete root configuration files like package.json or vite.config.ts."""
        try:
            target = _resolve_safe_path(file_path)
            if file_path in {"package.json", "vite.config.ts", "index.html"}:
                return f"Protected file '{file_path}' cannot be deleted."
            if not target.exists():
                return f"File '{file_path}' does not exist."
            if target.is_dir():
                return f"'{file_path}' is a directory. Use careful file-by-file deletion."
            
            target.unlink()
            return f"Successfully deleted '{file_path}'."
        except Exception as e:
            return f"Error deleting file '{file_path}': {str(e)}"

    @tool
    def read_sandbox_logs(max_lines: int = 40) -> str:
        """Reads recent runtime output and error logs from the running sandbox server."""
        try:
            log_path = base_dir / "sandbox.log"
            if not log_path.exists():
                return "No sandbox logs available yet."
            
            lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
            tail = lines[-max_lines:] if len(lines) > max_lines else lines
            if not tail:
                return "Sandbox log is empty."
            return "Recent Sandbox Logs:\n" + "\n".join(tail)
        except Exception as e:
            return f"Error reading sandbox logs: {str(e)}"

    @tool
    def verify_workspace() -> str:
        """Validates all Python files and verifies the React Vite build.
        Use this tool before reporting task completion to ensure no files have syntax, compilation, or frontend build errors."""
        try:
            import py_compile
            errors = []
            checked = 0
            ignored = {"__pycache__", ".venv", "venv", ".git", "node_modules", "dist"}
            
            for root, dirs, files in os.walk(base_dir):
                dirs[:] = [d for d in dirs if d not in ignored]
                for f in files:
                    if f.endswith(".py"):
                        checked += 1
                        file_abs = os.path.join(root, f)
                        rel_path = os.path.relpath(file_abs, base_dir)
                        try:
                            py_compile.compile(file_abs, doraise=True)
                        except py_compile.PyCompileError as e:
                            errors.append(f"- {rel_path}: {e.msg}")
            
            if errors:
                return "Verification FAILED with the following compilation errors:\n" + "\n".join(errors) + "\nPlease fix these errors before finishing."
            
            # Verify React Vite build if package.json exists
            if (base_dir / "package.json").exists():
                build_err = _rebuild_spa()
                if build_err:
                    return f"Verification FAILED: React Vite build failed:\n{build_err}\nPlease fix this error before finishing."

            return f"Verification SUCCESS: React Vite build succeeded with 0 errors."
        except Exception as e:
            return f"Error verifying workspace: {str(e)}"

    @tool
    def install_package(package_name: str) -> str:
        """Installs a python package into the runtime environment using pip (e.g. 'faker', 'httpx')."""
        try:
            import re
            clean_name = package_name.strip()
            if not re.match(r"^[A-Za-z0-9_.\-\[\]><=]+$", clean_name):
                return f"Invalid package name: {clean_name}"
            
            from backend.trivia.sandbox.manager import sandbox_manager
            project_id = base_dir.name
            code, stdout, stderr = sandbox_manager.exec_in_sandbox(
                project_id,
                ["pip", "install", clean_name],
                timeout=60
            )
            if code == 0:
                # Synchronize to workspace requirements.txt so dependencies persist across sandbox restarts and deployments
                req_file = base_dir / "requirements.txt"
                existing_lines = []
                if req_file.exists():
                    existing_lines = [l.strip() for l in req_file.read_text(encoding="utf-8", errors="replace").splitlines()]
                
                pkg_base = re.split(r"[><=~]", clean_name)[0].strip().lower()
                already_present = any(re.split(r"[><=~]", l)[0].strip().lower() == pkg_base for l in existing_lines if l and not l.startswith("#"))
                if not already_present:
                    existing_lines.append(clean_name)
                    req_file.write_text("\n".join(existing_lines) + "\n", encoding="utf-8")
                
                return f"Successfully installed '{clean_name}' in sandbox and saved to requirements.txt."
            return f"Error installing '{clean_name}':\n{stderr or stdout}"
        except Exception as e:
            return f"Error installing package: {str(e)}"

    @tool
    def inspect_database() -> str:
        """Inspects the project's local SQLite database ('db.sqlite3') and returns a summary of existing tables, columns, and row counts."""
        try:
            db_path = base_dir / "db.sqlite3"
            if not db_path.exists():
                return "Database file 'db.sqlite3' does not exist yet in workspace."
            import sqlite3
            conn = sqlite3.connect(str(db_path))
            cursor = conn.cursor()
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';")
            tables = [r[0] for r in cursor.fetchall()]
            if not tables:
                return "Database 'db.sqlite3' is active but has no user tables."
            summary = []
            for t in tables:
                cursor.execute(f"PRAGMA table_info('{t}');")
                cols = [f"{col[1]} ({col[2]})" for col in cursor.fetchall()]
                cursor.execute(f"SELECT COUNT(*) FROM '{t}';")
                count = cursor.fetchone()[0]
                summary.append(f"Table '{t}' ({count} rows):\n  Columns: {', '.join(cols)}")
            conn.close()
            return "\n\n".join(summary)
        except Exception as e:
            return f"Error inspecting database: {str(e)}"

    @tool
    def execute_sql(sql_query: str) -> str:
        """Executes a SQL query against the project's local SQLite database ('db.sqlite3').
        Supports CREATE TABLE, INSERT, UPDATE, DELETE, SELECT, etc.
        Any tables created or modified here are instantly viewable in the Trivia Database Studio tab."""
        try:
            db_path = base_dir / "db.sqlite3"
            import sqlite3
            conn = sqlite3.connect(str(db_path))
            cursor = conn.cursor()
            cursor.execute(sql_query)
            if sql_query.strip().upper().startswith("SELECT") or "PRAGMA" in sql_query.upper():
                rows = cursor.fetchall()
                cols = [d[0] for d in cursor.description] if cursor.description else []
                conn.close()
                if not rows:
                    return f"Query returned 0 rows. Columns: {cols}"
                preview = [f"{dict(zip(cols, r))}" for r in rows[:15]]
                return f"Returned {len(rows)} rows (showing first {len(preview)}):\n" + "\n".join(preview)
            else:
                conn.commit()
                affected = cursor.rowcount
                conn.close()
                return f"Query executed successfully. Rows affected: {affected}. Changes are reflected in Database Studio."
        except Exception as e:
            return f"SQL execution error: {str(e)}"

    return [
        list_files, 
        read_file, 
        write_file, 
        edit_file, 
        delete_file, 
        read_sandbox_logs, 
        verify_workspace, 
        install_package,
        inspect_database,
        execute_sql,
    ]
