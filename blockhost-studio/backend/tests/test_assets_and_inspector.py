import io
import sys
import uuid
import pytest
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from fastapi import HTTPException, UploadFile
from backend.trivia.api.assets import (
    _sanitize_filename,
    _get_uploads_dir,
    ALLOWED_EXTENSIONS,
    MAX_FILE_SIZE,
)
from backend.trivia.agent.tools import create_workspace_tools
from backend.trivia.api.preview import _preview_interceptor_script
from backend.trivia.agent.prompt import TRIVIA_SYSTEM_PROMPT


def test_sanitize_filename_accepts_valid_extensions():
    clean_stem, ext = _sanitize_filename("my-Hero_photo.PNG")
    assert clean_stem == "my-hero_photo"
    assert ext == ".png"

    clean_stem, ext = _sanitize_filename("team avatar!@#.webp")
    assert "team" in clean_stem
    assert ext == ".webp"

    clean_stem, ext = _sanitize_filename("icon.svg")
    assert clean_stem == "icon"
    assert ext == ".svg"


def test_sanitize_filename_rejects_dangerous_extensions():
    for dangerous in ["script.js", "malware.exe", "page.html", "exploit.sh", "server.py"]:
        with pytest.raises(HTTPException) as exc:
            _sanitize_filename(dangerous)
        assert exc.value.status_code == 400
        assert "Unsupported file extension" in exc.value.detail


def test_get_uploads_dir_creates_public_uploads(tmp_path):
    uploads_dir = _get_uploads_dir(str(tmp_path))
    assert uploads_dir.exists()
    assert uploads_dir == tmp_path / "public" / "uploads"


def test_list_project_assets_tool(tmp_path):
    tools = {t.name: t for t in create_workspace_tools(str(tmp_path))}
    assert "list_project_assets" in tools
    asset_tool = tools["list_project_assets"]

    # When no directory exists
    empty_res = asset_tool.invoke({})
    assert "No uploaded assets found" in empty_res

    # Create uploads directory with some files
    uploads_dir = tmp_path / "public" / "uploads"
    uploads_dir.mkdir(parents=True, exist_ok=True)
    (uploads_dir / "product-1.png").write_text("dummy")
    (uploads_dir / "banner.jpg").write_text("dummy")
    (uploads_dir / ".hidden").write_text("secret")

    populated_res = asset_tool.invoke({})
    assert "/uploads/banner.jpg" in populated_res
    assert "/uploads/product-1.png" in populated_res
    assert ".hidden" not in populated_res


def test_preview_interceptor_includes_inspect_script():
    prefix = "/preview/test-project-123"
    script = _preview_interceptor_script(prefix)

    # Must contain Click-to-Inspect handler and postMessage types
    assert "trivia-set-inspect-mode" in script
    assert "trivia-inspect-select" in script
    assert "__studio_inspect_overlay" in script
    assert "isInspectMode" in script


def test_prompt_instructs_on_user_uploaded_assets():
    # Prompt must instruct the agent on using /uploads/ for user uploaded assets
    assert "/uploads/" in TRIVIA_SYSTEM_PROMPT
    assert "User-Uploaded Assets" in TRIVIA_SYSTEM_PROMPT
    assert "list_project_assets" in TRIVIA_SYSTEM_PROMPT
