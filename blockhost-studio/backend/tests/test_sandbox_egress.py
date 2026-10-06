"""Tests for sandbox egress policy helpers (sandbox/manager.py)."""

from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import pytest

from backend.trivia.sandbox.manager import (
    EGRESS_NETWORK,
    EGRESS_PROXY_CONTAINER,
    EGRESS_PROXY_PORT,
    parse_allowlist,
    sandbox_network_args,
)


def test_parse_allowlist():
    assert parse_allowlist("a.com, b.org,,c.net ,") == ["a.com", "b.org", "c.net"]
    assert parse_allowlist("") == []
    assert parse_allowlist("  ") == []


def test_proxy_mode_attaches_internal_network_and_proxy_env():
    flags, env_pairs = sandbox_network_args("proxy")
    assert flags == ["--network", EGRESS_NETWORK]
    proxy_url = f"http://{EGRESS_PROXY_CONTAINER}:{EGRESS_PROXY_PORT}"
    assert env_pairs == [
        "-e", f"HTTP_PROXY={proxy_url}",
        "-e", f"HTTPS_PROXY={proxy_url}",
        "-e", "NO_PROXY=localhost,127.0.0.1",
    ]


def test_deny_mode_blocks_egress_without_proxy():
    flags, env_pairs = sandbox_network_args("deny")
    assert flags == ["--network", EGRESS_NETWORK]
    assert env_pairs == []


def test_open_mode_is_untouched_default_bridge():
    flags, env_pairs = sandbox_network_args("open")
    assert flags == []
    assert env_pairs == []
