import os
import sys
import uuid
import socket
import subprocess
import signal
import shutil
import time
import re
import logging
from pathlib import Path
from typing import Tuple, Optional, List

from backend.trivia.config import settings

logger = logging.getLogger(__name__)


class SandboxUnavailableError(Exception):
    """Raised when an isolated sandbox container cannot be spawned safely."""
    pass


_PROJECT_ID_RE = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")


def _validate_project_id(project_id: str) -> str:
    """Defense-in-depth: project ids are always server-generated UUIDs.

    They are interpolated into the container's shell start script and joined
    into filesystem paths (workspaces, sandbox.log), so anything that is not
    a strict UUID must be refused before it can become path traversal or
    command injection via a future caller.
    """
    pid = str(project_id)
    if not _PROJECT_ID_RE.match(pid):
        raise SandboxUnavailableError(f"Invalid project id: {pid!r}")
    return pid


# Sandbox egress: preview containers live on an --internal Docker network with
# no direct internet route. In "proxy" mode the only way out is a squid proxy
# container restricted to SANDBOX_EGRESS_ALLOWLIST domains; "deny" keeps the
# internal network without a proxy; "open" restores the legacy default bridge.
EGRESS_NETWORK = "trivia-sandboxes"
EGRESS_PROXY_CONTAINER = "trivia-egress-proxy"
EGRESS_PROXY_IMAGE = "trivia-egress-proxy:latest"
EGRESS_PROXY_PORT = 3128


def parse_allowlist(raw: str) -> list[str]:
    """Parse the comma-separated SANDBOX_EGRESS_ALLOWLIST value."""
    return [d.strip() for d in raw.split(",") if d.strip()]


def sandbox_network_args(mode: str) -> tuple[list[str], list[str]]:
    """Pure: (docker flags, ["-e", "K=V", ...] env pairs) for the egress mode."""
    if mode == "open":
        return [], []
    flags = ["--network", EGRESS_NETWORK]
    if mode != "proxy":
        return flags, []
    proxy_url = f"http://{EGRESS_PROXY_CONTAINER}:{EGRESS_PROXY_PORT}"
    env_pairs: list[str] = []
    for value in (
        f"HTTP_PROXY={proxy_url}",
        f"HTTPS_PROXY={proxy_url}",
        "NO_PROXY=localhost,127.0.0.1",
    ):
        env_pairs.extend(["-e", value])
    return flags, env_pairs


class SandboxManager:
    def __init__(self, workspaces_dir: str = "workspaces"):
        self.workspaces_dir = Path(workspaces_dir).resolve()
        self.workspaces_dir.mkdir(parents=True, exist_ok=True)
        self.last_accessed: dict[str, float] = {}

    def touch(self, project_id: str):
        """Updates the last accessed timestamp for this project's sandbox."""
        self.last_accessed[str(project_id)] = time.time()

    def _get_free_port(self) -> int:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(('', 0))
            return s.getsockname()[1]

    def _is_docker_available(self) -> bool:
        if not getattr(settings, "USE_DOCKER_SANDBOX", True):
            return False
        try:
            res = subprocess.run(
                ["docker", "info"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=3
            )
            return res.returncode == 0
        except Exception:
            return False

    def _is_runsc_available(self) -> bool:
        """Checks if gVisor (runsc) runtime is installed and supported by Docker."""
        if hasattr(self, "_has_runsc"):
            return getattr(self, "_has_runsc")
        try:
            res = subprocess.run(
                ["docker", "info", "--format", "{{json .Runtimes}}"],
                capture_output=True,
                text=True,
                timeout=4
            )
            self._has_runsc = "runsc" in res.stdout
        except Exception:
            self._has_runsc = False
        return self._has_runsc

    def _ensure_egress_infra(self, mode: str) -> None:
        """Idempotently create the internal sandbox network (+ proxy container)."""
        res = subprocess.run(
            ["docker", "network", "inspect", EGRESS_NETWORK], capture_output=True, timeout=5
        )
        if res.returncode != 0:
            create = subprocess.run(
                ["docker", "network", "create", "--internal", "--label", "app=trivia-sandbox", EGRESS_NETWORK],
                capture_output=True, text=True, timeout=10,
            )
            if create.returncode != 0:
                raise SandboxUnavailableError(f"Could not create sandbox network: {create.stderr.strip()}")
            logger.info("Created internal sandbox network %s (egress mode: %s)", EGRESS_NETWORK, mode)
        if mode == "proxy":
            self._ensure_egress_proxy()

    def _ensure_egress_proxy(self) -> None:
        inspect = subprocess.run(
            ["docker", "container", "inspect", EGRESS_PROXY_CONTAINER],
            capture_output=True, text=True, timeout=5,
        )
        if inspect.returncode != 0:
            self._build_egress_proxy_image_if_missing()
            run = subprocess.run(
                [
                    "docker", "run", "-d",
                    "--name", EGRESS_PROXY_CONTAINER,
                    "--restart", "unless-stopped",
                    "--network", "bridge",
                    "-e", f"SANDBOX_EGRESS_ALLOWLIST={settings.SANDBOX_EGRESS_ALLOWLIST}",
                    EGRESS_PROXY_IMAGE,
                ],
                capture_output=True, text=True, timeout=30,
            )
            if run.returncode != 0:
                raise SandboxUnavailableError(f"Could not start egress proxy: {run.stderr.strip()}")
            connect = subprocess.run(
                ["docker", "network", "connect", EGRESS_NETWORK, EGRESS_PROXY_CONTAINER],
                capture_output=True, text=True, timeout=10,
            )
            if connect.returncode != 0:
                raise SandboxUnavailableError(
                    f"Could not attach egress proxy to sandbox network: {connect.stderr.strip()}"
                )
            logger.info(
                "Egress proxy started (allowlist: %s)", settings.SANDBOX_EGRESS_ALLOWLIST
            )
            return

        # Exists — recreate if the allowlist changed, start if stopped.
        env_dump = subprocess.run(
            ["docker", "inspect", "-f", "{{range .Config.Env}}{{println .}}{{end}}", EGRESS_PROXY_CONTAINER],
            capture_output=True, text=True, timeout=5,
        )
        current = next(
            (line for line in env_dump.stdout.splitlines() if line.startswith("SANDBOX_EGRESS_ALLOWLIST=")),
            "",
        )
        wanted = f"SANDBOX_EGRESS_ALLOWLIST={settings.SANDBOX_EGRESS_ALLOWLIST}"
        if current != wanted:
            subprocess.run(["docker", "rm", "-f", EGRESS_PROXY_CONTAINER], capture_output=True, timeout=10)
            self._ensure_egress_proxy()
            return
        state = subprocess.run(
            ["docker", "inspect", "-f", "{{.State.Running}}", EGRESS_PROXY_CONTAINER],
            capture_output=True, text=True, timeout=5,
        )
        if state.stdout.strip() != "true":
            subprocess.run(["docker", "start", EGRESS_PROXY_CONTAINER], capture_output=True, timeout=10)

    def _build_egress_proxy_image_if_missing(self) -> None:
        check = subprocess.run(
            ["docker", "image", "inspect", EGRESS_PROXY_IMAGE], capture_output=True, timeout=5
        )
        if check.returncode == 0:
            return
        docker_dir = Path(__file__).resolve().parents[3] / "docker"
        if not (docker_dir / "Dockerfile.egress-proxy").exists():
            raise SandboxUnavailableError(
                f"Egress proxy image {EGRESS_PROXY_IMAGE} is missing and no Dockerfile.egress-proxy was found to build it."
            )
        logger.info("Building egress proxy image %s ...", EGRESS_PROXY_IMAGE)
        build = subprocess.run(
            ["docker", "build", "-f", str(docker_dir / "Dockerfile.egress-proxy"), "-t", EGRESS_PROXY_IMAGE, str(docker_dir)],
            capture_output=True, text=True, timeout=300,
        )
        if build.returncode != 0:
            raise SandboxUnavailableError(f"Egress proxy image build failed: {build.stderr[-400:]}")

    def _get_container_name(self, project_id: str) -> str:
        return f"trivia-sandbox-{project_id}"

    def _get_docker_mapped_port(self, container_name: str, target_port: int = 8000) -> Optional[int]:
        try:
            res = subprocess.run(
                ["docker", "port", container_name, str(target_port)],
                capture_output=True,
                text=True,
                timeout=5
            )
            if res.returncode == 0 and res.stdout.strip():
                # Formats can be "127.0.0.1:32768" or "0.0.0.0:32768"
                first_line = res.stdout.strip().splitlines()[0]
                port_match = re.search(r":(\d+)$", first_line)
                if port_match:
                    return int(port_match.group(1))
        except Exception as e:
            logger.warning(f"Error inspecting docker port for {container_name}: {e}")
        return None

    def is_sandbox_running(self, project_id: str, pid: Optional[int] = None) -> bool:
        """Checks if a sandbox is currently active (via Docker container or host process)."""
        if self._is_docker_available():
            container_name = self._get_container_name(project_id)
            try:
                res = subprocess.run(
                    ["docker", "inspect", "-f", "{{.State.Running}}", container_name],
                    capture_output=True,
                    text=True,
                    timeout=5
                )
                if res.returncode == 0 and res.stdout.strip().lower() == "true":
                    return True
            except Exception:
                pass

        if pid:
            try:
                os.kill(pid, 0)
                return True
            except OSError:
                return False
        return False

    def _create_boilerplate(self, project_dir: Path):
        """Scaffolds a modern, ultra-fast React + TypeScript + Vite + Tailwind CSS web application."""
        # 1. Database & Environment Auto-Provisioning
        env_file = project_dir / ".env"
        if not env_file.exists():
            env_file.write_text("VITE_APP_TITLE=Blockhost Studio App\nPORT=8000\n", encoding="utf-8")

        db_file = project_dir / "db.sqlite3"
        if not db_file.exists():
            import sqlite3
            s_conn = sqlite3.connect(str(db_file))
            s_conn.execute("CREATE TABLE IF NOT EXISTS _schema_meta (initialized_at DATETIME DEFAULT CURRENT_TIMESTAMP)")
            s_conn.commit()
            s_conn.close()

        # 2. Package manifest
        package_json = project_dir / "package.json"
        package_json.write_text("""{
  "name": "trivia-app",
  "private": true,
  "version": "0.1.0",
  "type": "module",
  "scripts": {
    "dev": "vite --host 0.0.0.0 --port 8000",
    "build": "vite build",
    "preview": "vite preview --host 0.0.0.0 --port 8000"
  },
  "dependencies": {
    "react": "^18.3.1",
    "react-dom": "^18.3.1",
    "lucide-react": "^0.439.0",
    "clsx": "^2.1.1",
    "tailwind-merge": "^2.5.2"
  },
  "devDependencies": {
    "@vitejs/plugin-react": "^4.3.1",
    "vite": "^5.4.2",
    "tailwindcss": "^3.4.10",
    "autoprefixer": "^10.4.20",
    "postcss": "^8.4.41",
    "typescript": "^5.5.3",
    "@types/react": "^18.3.3",
    "@types/react-dom": "^18.3.0"
  }
}
""", encoding="utf-8")

        # 3. Vite Configuration
        vite_config = project_dir / "vite.config.ts"
        vite_config.write_text("""import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  server: {
    host: '0.0.0.0',
    port: 8000,
    strictPort: true,
  },
});
""", encoding="utf-8")

        # 4. Tailwind & PostCSS Config
        tailwind_config = project_dir / "tailwind.config.js"
        tailwind_config.write_text("""/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {},
  },
  plugins: [],
};
""", encoding="utf-8")

        postcss_config = project_dir / "postcss.config.js"
        postcss_config.write_text("""export default {
  plugins: {
    tailwindcss: {},
    autoprefixer: {},
  },
};
""", encoding="utf-8")

        # 5. TypeScript Config
        tsconfig = project_dir / "tsconfig.json"
        tsconfig.write_text("""{
  "compilerOptions": {
    "target": "ES2020",
    "useDefineForClassFields": true,
    "lib": ["ES2020", "DOM", "DOM.Iterable"],
    "module": "ESNext",
    "skipLibCheck": true,
    "moduleResolution": "bundler",
    "allowImportingTsExtensions": true,
    "resolveJsonModule": true,
    "isolatedModules": true,
    "noEmit": true,
    "jsx": "react-jsx",
    "strict": false
  },
  "include": ["src"]
}
""", encoding="utf-8")

        # 6. HTML Shell
        index_html = project_dir / "index.html"
        index_html.write_text("""<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>Blockhost Studio App</title>
  </head>
  <body class="bg-zinc-950 text-white min-h-screen">
    <div id="root"></div>
    <script type="module" src="/src/main.tsx"></script>
  </body>
</html>
""", encoding="utf-8")

        # 7. Source Directory & Starter App
        src_dir = project_dir / "src"
        src_dir.mkdir(parents=True, exist_ok=True)

        main_tsx = src_dir / "main.tsx"
        main_tsx.write_text("""import React from 'react';
import ReactDOM from 'react-dom/client';
import App from './App';
import './index.css';

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);
""", encoding="utf-8")

        index_css = src_dir / "index.css"
        index_css.write_text("""@tailwind base;
@tailwind components;
@tailwind utilities;

body {
  margin: 0;
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, Cantarell, sans-serif;
  background-color: #09090b;
  color: #fafafa;
}
""", encoding="utf-8")

        app_tsx = src_dir / "App.tsx"
        app_tsx.write_text("""import React, { useState } from 'react';
import { Sparkles, Heart, Rocket, Layers, Code, Zap } from 'lucide-react';

export default function App() {
  const [likes, setLikes] = useState(0);

  return (
    <div className="min-h-screen bg-zinc-950 text-zinc-100 flex flex-col items-center justify-center p-6 selection:bg-pink-500/30 selection:text-pink-200">
      {/* Background glow */}
      <div className="absolute top-1/3 left-1/2 -translate-x-1/2 -translate-y-1/2 w-96 h-96 bg-pink-500/10 rounded-full blur-3xl pointer-events-none" />

      <div className="relative z-10 max-w-lg w-full p-8 rounded-3xl bg-zinc-900/90 border border-zinc-800 shadow-2xl text-center space-y-6">
        <div className="inline-flex p-3 rounded-2xl bg-gradient-to-br from-pink-500 to-rose-600 text-white shadow-lg shadow-pink-500/25">
          <Sparkles className="w-8 h-8" />
        </div>

        <div>
          <h1 className="text-3xl font-extrabold tracking-tight text-white">
            Welcome to Blockhost Studio
          </h1>
          <p className="text-sm text-zinc-400 mt-2 leading-relaxed">
            Your full-stack application is ready. Ask the AI assistant on the left to build features, design pages, or add logic.
          </p>
        </div>

        <div className="flex items-center justify-center gap-2">
          <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-pink-500/10 text-pink-400 border border-pink-500/20">
            <Zap className="w-3.5 h-3.5" />
            React + Vite + Tailwind
          </span>
        </div>

        <div className="pt-2">
          <button
            onClick={() => setLikes(likes + 1)}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-zinc-800 hover:bg-zinc-700 text-white font-semibold text-sm border border-zinc-700 hover:border-pink-500/40 transition-all cursor-pointer shadow-md hover:scale-105 active:scale-95"
          >
            <Heart className={`w-4 h-4 transition-colors ${likes > 0 ? 'text-rose-500 fill-rose-500' : 'text-zinc-400'}`} />
            <span>{likes} {likes === 1 ? 'Star' : 'Stars'}</span>
          </button>
        </div>
      </div>
    </div>
  );
}
""", encoding="utf-8")

        # 8. Blockhost Deployment Manifest
        blockhost_toml = project_dir / "blockhost.toml"
        blockhost_toml.write_text("""[project]
name = "trivia-app"
framework = "react"
build_command = "npm run build"
publish_dir = "dist"

[env]
PORT = 8000
NODE_VERSION = "20"

[deploy]
target = "blockhost"
""", encoding="utf-8")

    def init_workspace(self, project_id: str) -> str:
        _validate_project_id(project_id)
        project_dir = self.workspaces_dir / project_id
        if project_dir.exists():
            shutil.rmtree(project_dir)
        project_dir.mkdir(parents=True)
        
        self._create_boilerplate(project_dir)
        return str(project_dir.absolute())

    def _ensure_sandbox_dependencies(self, project_id: str, container_name: str):
        """Restores packages listed in requirements.txt if they are not already installed."""
        req_path = self.workspaces_dir / project_id / "requirements.txt"
        if not req_path.exists():
            return
        try:
            lines = [l.strip() for l in req_path.read_text(encoding="utf-8", errors="replace").splitlines() if l.strip() and not l.startswith("#")]
            extra_pkgs = [p for p in lines if p.lower() not in {"fastapi", "uvicorn", "xania"}]
            if extra_pkgs:
                logger.info(f"Syncing {len(extra_pkgs)} requirements for {container_name}: {extra_pkgs}")
                subprocess.run(
                    ["docker", "exec", container_name, "pip", "install", "-r", "/workspace/requirements.txt"],
                    capture_output=True,
                    timeout=30
                )
        except Exception as e:
            logger.warning(f"Failed to auto-restore dependencies for {project_id}: {e}")

    def start_sandbox(self, project_id: str) -> Tuple[int, int]:
        """Starts the project sandbox with live reload, returning (port, pid_or_zero)"""
        _validate_project_id(project_id)
        project_dir = (self.workspaces_dir / project_id).resolve()
        if not project_dir.exists():
            raise FileNotFoundError(f"Workspace {project_id} does not exist.")

        # 1. Attempt Docker container sandbox if Docker is available
        if self._is_docker_available():
            container_name = self._get_container_name(project_id)
            
            # Check if container already exists
            inspect_res = subprocess.run(
                ["docker", "inspect", "-f", "{{.State.Running}}", container_name],
                capture_output=True,
                text=True,
                timeout=5
            )
            
            if inspect_res.returncode == 0:
                is_running = inspect_res.stdout.strip().lower() == "true"
                if is_running:
                    port = self._get_docker_mapped_port(container_name)
                    if port:
                        self.touch(project_id)
                        return port, 0
                else:
                    # Container exists but is stopped; start it (wake-on-request)
                    subprocess.run(["docker", "start", container_name], capture_output=True, timeout=10)
                    time.sleep(1)
                    port = self._get_docker_mapped_port(container_name)
                    if port:
                        self._ensure_sandbox_dependencies(project_id, container_name)
                        self.touch(project_id)
                        return port, 0
                # If stopped container port cannot be retrieved, remove it
                subprocess.run(["docker", "rm", "-f", container_name], capture_output=True, timeout=5)

            # Sandbox runs as uid 1000; keep the workspace group-writable for a
            # dedicated sandbox group rather than world-writable.
            try:
                gid = int(getattr(settings, "SANDBOX_GROUP_GID", 0) or 0)
                if gid:
                    os.chown(project_dir, -1, gid)
                    perms_dir, perms_file = 0o770, 0o660
                else:
                    if not getattr(settings, "PRODUCTION_MODE", False):
                        logger.warning(
                            "SANDBOX_GROUP_GID unset — workspace %s will be world-writable "
                            "(0777); set a dedicated sandbox group on multi-user hosts",
                            project_dir,
                        )
                    perms_dir, perms_file = 0o777, 0o666
                os.chmod(project_dir, perms_dir)
                for root, dirs, files in os.walk(project_dir):
                    for d in dirs:
                        if gid:
                            os.chown(os.path.join(root, d), -1, gid)
                        os.chmod(os.path.join(root, d), perms_dir)
                    for f in files:
                        if gid:
                            os.chown(os.path.join(root, f), -1, gid)
                        os.chmod(os.path.join(root, f), perms_file)
            except Exception as e:
                logger.warning(f"Could not adjust workspace permissions on {project_dir}: {e}")

            # Spawn isolated Docker container
            image_name = getattr(settings, "DOCKER_SANDBOX_IMAGE", "trivia-sandbox:latest")
            mem_limit = getattr(settings, "SANDBOX_MEMORY_LIMIT", "512m")
            cpu_limit = getattr(settings, "SANDBOX_CPU_LIMIT", "1.0")
            pids_limit = str(getattr(settings, "SANDBOX_PIDS_LIMIT", 100))

            egress_mode = str(getattr(settings, "SANDBOX_EGRESS", "proxy")).strip().lower()
            if egress_mode not in {"proxy", "deny", "open"}:
                logger.warning("Invalid SANDBOX_EGRESS %r; falling back to 'proxy'", egress_mode)
                egress_mode = "proxy"
            if egress_mode != "open":
                self._ensure_egress_infra(egress_mode)
            net_flags, proxy_env = sandbox_network_args(egress_mode)

            cmd = [
                "docker", "run", "-d",
                "--name", container_name,
                "-p", "127.0.0.1::8000",
                "-v", f"{project_dir}:/workspace",
                "--memory", mem_limit,
                "--memory-swap", mem_limit,
                "--cpus", cpu_limit,
                "--pids-limit", pids_limit,
                "--cap-drop=ALL",
                "--security-opt", "no-new-privileges:true",
                "--log-opt", "max-size=50m",
                "--log-opt", "max-file=3",
                "--add-host", "169.254.169.254:127.0.0.1",
                "--add-host", "metadata.google.internal:127.0.0.1",
                "--label", "app=trivia-sandbox",
                "--label", f"project_id={project_id}",
            ]
            cmd.extend(net_flags)
            cmd.extend(proxy_env)

            if self._is_runsc_available():
                logger.info(f"Using gVisor runsc sandbox runtime for {container_name}")
                cmd.extend(["--runtime", "runsc"])
            else:
                logger.info(f"gVisor runsc not detected; falling back to hardened Linux namespaces for {container_name}")

            start_script = (
                "if [ -f /workspace/package.json ]; then "
                "  if [ ! -d /workspace/node_modules ] && [ -d /opt/xania-cache/node_modules ]; then "
                "    cp -r /opt/xania-cache/node_modules /workspace/ 2>/dev/null || true; "
                "  fi; "
                "  chmod -R 777 /workspace/node_modules 2>/dev/null || true; "
                f"  cd /workspace && npm run dev -- --host 0.0.0.0 --port 8000 --base /preview/{project_id}/; "
                "elif [ -f /workspace/main.py ]; then "
                "  uvicorn main:app --host 0.0.0.0 --port 8000 --reload --reload-dir /workspace; "
                "else "
                f"  cd /workspace && npx vite --host 0.0.0.0 --port 8000 --base /preview/{project_id}/; "
                "fi"
            )
            cmd.extend([image_name, "sh", "-c", start_script])

            run_res = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
            if run_res.returncode == 0:
                # Wait briefly for sandbox server to bind and retrieve mapped port
                for _ in range(15):
                    time.sleep(0.5)
                    port = self._get_docker_mapped_port(container_name)
                    if port:
                        self._ensure_sandbox_dependencies(project_id, container_name)
                        self.touch(project_id)
                        return port, 0
                subprocess.run(["docker", "rm", "-f", container_name], capture_output=True, timeout=5)
                raise SandboxUnavailableError(f"Container {container_name} started but port mapping timed out.")
            else:
                logger.error(f"Docker sandbox run failed: {run_res.stderr}")
                raise SandboxUnavailableError(f"Docker sandbox failed to start: {run_res.stderr.strip()}")

        # 2. Refuse host execution unless explicitly enabled via ALLOW_UNSAFE_HOST_SANDBOX
        if getattr(settings, "ALLOW_UNSAFE_HOST_SANDBOX", False):
            logger.warning("DANGER: Executing sandbox directly on host process. ALLOW_UNSAFE_HOST_SANDBOX is enabled.")
            port = self._get_free_port()
            log_path = project_dir / "sandbox.log"
            log_file = open(log_path, "a", encoding="utf-8")
            
            if (project_dir / "package.json").exists():
                process = subprocess.Popen(
                    ["npm", "run", "dev", "--", "--host", "127.0.0.1", "--port", str(port), "--base", f"/preview/{project_id}/"],
                    cwd=str(project_dir),
                    stdout=log_file,
                    stderr=subprocess.STDOUT,
                    start_new_session=True,
                )
            else:
                process = subprocess.Popen(
                    [
                        sys.executable, "-m", "uvicorn", "main:app",
                        "--host", "127.0.0.1",
                        "--port", str(port),
                        "--reload",
                        "--reload-dir", ".",
                    ],
                    cwd=str(project_dir),
                    stdout=log_file,
                    stderr=subprocess.STDOUT,
                    start_new_session=True,
                )
            self.touch(project_id)
            return port, process.pid

        raise SandboxUnavailableError("Docker daemon is unreachable. Refusing to run untrusted code on the host server.")

    def stop_sandbox(self, project_id: Optional[str] = None, pid: Optional[int] = None):
        """Stops the sandbox container and/or host process."""
        if project_id:
            _validate_project_id(project_id)
            self.last_accessed.pop(str(project_id), None)
            if self._is_docker_available():
                container_name = self._get_container_name(project_id)
                try:
                    subprocess.run(["docker", "stop", "-t", "2", container_name], capture_output=True, timeout=6)
                    subprocess.run(["docker", "rm", "-f", container_name], capture_output=True, timeout=5)
                except Exception as e:
                    logger.warning(f"Error stopping container {container_name}: {e}")

        if pid:
            try:
                os.killpg(pid, signal.SIGTERM)
            except OSError:
                try:
                    os.kill(pid, signal.SIGTERM)
                except OSError:
                    pass

    def reap_idle_sandboxes(self, idle_timeout_seconds: int = 900) -> List[str]:
        """Stops and cleans up sandbox containers that have been idle for > idle_timeout_seconds."""
        reaped_projects = []
        now = time.time()

        if self._is_docker_available():
            try:
                res = subprocess.run(
                    ["docker", "ps", "--filter", "label=app=trivia-sandbox", "--format", "{{.Names}}\t{{.Labels}}"],
                    capture_output=True,
                    text=True,
                    timeout=10,
                )
                if res.returncode == 0 and res.stdout.strip():
                    for line in res.stdout.strip().splitlines():
                        parts = line.split("\t")
                        if not parts:
                            continue
                        container_name = parts[0]
                        labels_str = parts[1] if len(parts) > 1 else ""
                        
                        match = re.search(r"project_id=([0-9a-fA-F-]+)", labels_str)
                        if match:
                            proj_id = match.group(1)
                        elif container_name.startswith("trivia-sandbox-"):
                            proj_id = container_name[len("trivia-sandbox-"):]
                        else:
                            continue

                        last_active = self.last_accessed.get(proj_id, 0)
                        if now - last_active > idle_timeout_seconds:
                            logger.info(f"Reaping idle sandbox container: {container_name} (idle for {int(now - last_active)}s)")
                            self.stop_sandbox(project_id=proj_id)
                            reaped_projects.append(proj_id)
            except Exception as e:
                logger.error(f"Error checking idle containers during sandbox reap: {e}")

        return reaped_projects

    def restart_sandbox(self, project_id: str, current_pid: Optional[int] = None) -> Tuple[int, int]:
        """Restarts the sandbox container or process."""
        _validate_project_id(project_id)
        self.touch(project_id)
        if self._is_docker_available():
            container_name = self._get_container_name(project_id)
            res = subprocess.run(["docker", "restart", "-t", "2", container_name], capture_output=True, timeout=8)
            if res.returncode == 0:
                port = self._get_docker_mapped_port(container_name)
                if port:
                    return port, 0

        if current_pid:
            self.stop_sandbox(project_id=project_id, pid=current_pid)
        return self.start_sandbox(project_id)

    def get_sandbox_logs(self, project_id: str, max_lines: int = 100) -> str:
        """Retrieves recent logs for this sandbox container or log file."""
        _validate_project_id(project_id)
        self.touch(project_id)
        if self._is_docker_available():
            container_name = self._get_container_name(project_id)
            try:
                res = subprocess.run(
                    ["docker", "logs", "--tail", str(max_lines), container_name],
                    capture_output=True,
                    text=True,
                    timeout=5
                )
                if res.returncode == 0 and (res.stdout or res.stderr):
                    # Combine stdout and stderr
                    combined = (res.stdout or "") + (res.stderr or "")
                    return combined.strip()
            except Exception:
                pass

        # Fallback to local sandbox.log file
        log_path = self.workspaces_dir / project_id / "sandbox.log"
        if not log_path.exists():
            return ""
        try:
            lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
            return "\n".join(lines[-max_lines:])
        except Exception:
            return ""

    def exec_in_sandbox(self, project_id: str, cmd: List[str], workdir: Optional[str] = None, timeout: int = 60) -> Tuple[int, str, str]:
        """Executes a command inside the project's sandbox container."""
        _validate_project_id(project_id)
        self.touch(project_id)
        if self._is_docker_available():
            container_name = self._get_container_name(project_id)
            try:
                docker_cmd = ["docker", "exec"]
                if workdir:
                    docker_cmd.extend(["-w", workdir])
                docker_cmd.extend([container_name] + cmd)
                res = subprocess.run(docker_cmd, capture_output=True, text=True, timeout=timeout)
                return res.returncode, res.stdout, res.stderr
            except Exception as e:
                return 1, "", str(e)

        # Prohibit host execution unless explicitly enabled via ALLOW_UNSAFE_HOST_SANDBOX
        if getattr(settings, "ALLOW_UNSAFE_HOST_SANDBOX", False):
            logger.warning("DANGER: Executing sandbox command directly on host process. ALLOW_UNSAFE_HOST_SANDBOX is enabled.")
            try:
                project_dir = (self.workspaces_dir / project_id / (workdir.lstrip("/") if workdir and not workdir.startswith("/workspace") else (workdir.replace("/workspace", "").lstrip("/") if workdir else ""))).resolve()
                res = subprocess.run(cmd, cwd=str(project_dir), capture_output=True, text=True, timeout=timeout)
                return res.returncode, res.stdout, res.stderr
            except Exception as e:
                return 1, "", str(e)

        raise SandboxUnavailableError(
            "Isolated sandbox container is unavailable. Direct command execution on the host server is prohibited for security."
        )

sandbox_manager = SandboxManager()
