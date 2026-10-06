"""Canonical workspace ignore rules.

One source of truth for what Studio leaves out when it lists, snapshots,
restores, or pushes a workspace: the file explorer (api/projects.py), version
snapshots (services/snapshot_store.py), the agent's list_files tool
(agent/tools.py), and the GitHub push walk all share these rules.

bundler.py deliberately keeps its own fnmatch-pattern system on top (it also
honours .gitignore/.blockignore files and has root-only rules for
dist/build/out); its name set mirrors this module.
"""

from __future__ import annotations

IGNORED_NAMES: frozenset[str] = frozenset(
    {
        # dependency / build output dirs
        "node_modules",
        ".vite",
        "dist",
        ".next",
        "build",
        ".turbo",
        ".cache",
        # python
        "__pycache__",
        ".venv",
        "venv",
        ".pytest_cache",
        # VCS
        ".git",
        # runtime artifacts & lockfiles
        "sandbox.log",
        "package-lock.json",
        "yarn.lock",
        "pnpm-lock.yaml",
        # local databases
        "db.sqlite3",
    }
)


def is_ignored_dir(name: str) -> bool:
    """True when a directory should be pruned during workspace walks."""
    return name in IGNORED_NAMES or name.startswith(".")


def is_ignored_file(name: str) -> bool:
    """True when a file should be skipped during workspace walks."""
    return name in IGNORED_NAMES or name.startswith(".") or name.endswith(".pyc")
