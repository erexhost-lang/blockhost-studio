from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List, Optional
from collections import deque
from pathlib import Path
from pydantic import BaseModel
import uuid
import json
import asyncio
import time
import logging

from backend.trivia.config import settings

logger = logging.getLogger(__name__)

_user_request_history: dict[str, deque] = {}

def _check_rate_limit(user_id: uuid.UUID, max_requests: int = 15, window_seconds: int = 60):
    """Shared Redis-backed limiter (per-process fallback in single-worker dev)."""
    try:
        check_rate_limit(
            f"studio:chat:{user_id}",
            limit=max_requests,
            window_seconds=window_seconds,
        )
    except HTTPException:
        raise
    except Exception as e:  # limiter itself must never 500 a chat request
        logger.warning("Chat rate limiter error: %s", e)

import re

_REDACTION_PATTERNS = [
    # OpenAI API Keys
    (re.compile(r"sk-(?:proj-)?[A-Za-z0-9_\-]{32,}", re.IGNORECASE), "[REDACTED_OPENAI_KEY]"),
    # Anthropic API Keys
    (re.compile(r"sk-ant-[A-Za-z0-9_\-]{32,}", re.IGNORECASE), "[REDACTED_ANTHROPIC_KEY]"),
    # GitHub Personal Access Tokens
    (re.compile(r"gh[pousr]_[A-Za-z0-9_]{36,}", re.IGNORECASE), "[REDACTED_GITHUB_TOKEN]"),
    # AWS Access Keys
    (re.compile(r"(?:AKIA|ABIA|ACCA|ASIA)[0-9A-Z]{16}"), "[REDACTED_AWS_KEY]"),
    # Database Connection Strings with Passwords (Postgres, MySQL, MongoDB, Redis)
    (re.compile(r"((?:postgres(?:ql)?(?:\+[a-z0-9]+)?|mysql(?:\+[a-z0-9]+)?|mongodb(?:\+[a-z0-9]+)?|redis(?:\+[a-z0-9]+)?)://[^:@\s]+):([^@\s]+)@"), r"\1:***@"),
    # JWT tokens
    (re.compile(r"eyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"), "[REDACTED_JWT]"),
]

def redact_sensitive_tokens(text: str) -> str:
    """Scrubs API keys, database credentials, and auth tokens from chat streams and logs."""
    if not text or not isinstance(text, str):
        return text
    scrubbed = text
    for pattern, replacement in _REDACTION_PATTERNS:
        scrubbed = pattern.sub(replacement, scrubbed)
    return scrubbed

def _select_optimal_model(requested_model: Optional[str], prompt: str, history_len: int = 0) -> str:
    """Smart routing: routes cosmetic/small tweak prompts to fast models, and full app builds to frontier models."""
    if requested_model and requested_model.strip().lower() not in ("", "auto"):
        return requested_model.strip()
    default_model = getattr(settings, "LLM_MODEL", "openai/gpt-4o") or "openai/gpt-4o"
    use_openrouter = (
        "/" in default_model
        or "openrouter.ai" in (getattr(settings, "LLM_BASE_URL", "") or "").lower()
        or (getattr(settings, "OPENAI_API_KEY", "") or "").startswith("sk-or-")
        or bool(getattr(settings, "BLOCKHOST_API_URL", None))
    )
    msg_lower = (prompt or "").lower().strip()
    # Fast lightweight tweak heuristics
    is_tweak = len(msg_lower) < 160 and any(
        kw in msg_lower for kw in [
            "color", "background", "padding", "margin", "font", "typo", "text", "rename",
            "button", "label", "icon", "fix css", "center", "title", "border", "smaller", "bigger", "change header"
        ]
    )
    if is_tweak:
        return "openai/gpt-4o-mini" if use_openrouter else "gpt-4o-mini"
    return default_model

from backend.trivia.deps import get_db, get_current_user
from backend.trivia.services.rate_limit import check_rate_limit
from backend.trivia.db.session import AsyncSessionLocal
from backend.trivia.db.models import Project, User, Message, Version
from backend.trivia.schemas.projects import MessageResponse
from backend.trivia.agent.graph import build_graph, strip_leaked_blocks
from backend.trivia.sandbox.manager import sandbox_manager
from backend.trivia.services.credits import (
    CreditSpendError,
    fetch_blockhost_balance,
    fetch_user_openrouter_key,
    meter_prompt,
    settle_spend,
    sync_user_openrouter_usage,
)
from backend.trivia.services.snapshot_store import SnapshotCapError, snapshot_store
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from langgraph.errors import GraphRecursionError

router = APIRouter()


class _StreamMask:
    """Suppresses leaked <tool_call>/<think> XML from streamed content tokens.

    Token chunks can split the markers across boundaries, so incoming text is
    buffered: everything before a marker is emitted, the marker and its block
    are swallowed, and a trailing partial marker is held back until the next
    chunk resolves it. flush() releases whatever is still held at stream end.
    """

    _STARTS = ("<tool_call>", "<think>")
    _ENDS = ("</tool_call>", "</think>")

    def __init__(self) -> None:
        self._buffer = ""
        self._suppressing = False

    def feed(self, text: str) -> str:
        self._buffer += text
        out = []
        while True:
            if self._suppressing:
                idx, tag = self._find(self._ENDS)
                if idx is None:
                    # Swallow the suppressed block; keep only a tail that may
                    # be a partial end tag so it can resolve on the next chunk.
                    keep = self._partial_tail(self._ENDS)
                    self._buffer = self._buffer[len(self._buffer) - keep:]
                    return "".join(out)
                self._buffer = self._buffer[idx + len(tag):]
                self._suppressing = False
                continue
            idx, tag = self._find(self._STARTS)
            if idx is None:
                keep = self._partial_tail(self._STARTS)
                emit_upto = len(self._buffer) - keep
                out.append(self._buffer[:emit_upto])
                self._buffer = self._buffer[emit_upto:]
                return "".join(out)
            out.append(self._buffer[:idx])
            self._buffer = self._buffer[idx + len(tag):]
            self._suppressing = True

    def flush(self) -> str:
        if self._suppressing:
            self._buffer = ""
            return ""
        out, self._buffer = self._buffer, ""
        return out

    def _find(self, tags) -> tuple:
        best_idx, best_tag = None, None
        for tag in tags:
            idx = self._buffer.find(tag)
            if idx != -1 and (best_idx is None or idx < best_idx):
                best_idx, best_tag = idx, tag
        return best_idx, best_tag

    def _partial_tail(self, tags) -> int:
        """Length of the buffer suffix that is a proper prefix of any tag."""
        longest = max(len(t) for t in tags) - 1
        for keep in range(min(longest, len(self._buffer)), 0, -1):
            suffix = self._buffer[-keep:]
            if any(t.startswith(suffix) for t in tags):
                return keep
        return 0

class UploadedAssetItem(BaseModel):
    filename: str
    web_path: str
    mime_type: Optional[str] = None

class TargetElementInfo(BaseModel):
    tag: str
    id: Optional[str] = None
    className: Optional[str] = None
    text: Optional[str] = None
    html: Optional[str] = None
    selector: Optional[str] = None

class ChatRequest(BaseModel):
    message: str
    images: Optional[List[str]] = None
    uploaded_assets: Optional[List[UploadedAssetItem]] = None
    target_element: Optional[TargetElementInfo] = None
    api_key: Optional[str] = None
    model: Optional[str] = None
    base_url: Optional[str] = None

async def sse_format(data: dict) -> str:
    """Format data as Server-Sent Event."""
    return f"data: {json.dumps(data)}\n\n"

@router.get("/{project_id}/messages", response_model=List[MessageResponse])
async def get_messages(
    project_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Retrieve chat history for a project."""
    project_query = select(Project).where(Project.id == project_id, Project.owner_id == current_user.id)
    project = (await db.execute(project_query)).scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    messages_query = (
        select(Message)
        .where(Message.project_id == project_id)
        .order_by(Message.created_at.asc())
    )
    result = await db.execute(messages_query)
    return result.scalars().all()

@router.post("/{project_id}/restart")
async def restart_project_sandbox(
    project_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Restart the project's preview sandbox server."""
    project_query = select(Project).where(Project.id == project_id, Project.owner_id == current_user.id)
    project = (await db.execute(project_query)).scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    port, pid = sandbox_manager.restart_sandbox(str(project_id), project.sandbox_pid)
    project.sandbox_port = port
    project.sandbox_pid = pid
    project.status = "running"
    await db.commit()
    await db.refresh(project)

    return {"status": "restarted", "sandbox_port": port, "sandbox_pid": pid}

@router.post("/{project_id}/chat")
async def chat(
    project_id: uuid.UUID,
    request: ChatRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # 0. Rate limiting & pre-flight credit check
    _check_rate_limit(current_user.id)

    is_byok = bool(request.api_key or request.base_url)
    chosen_model = _select_optimal_model(request.model, request.message)

    if not is_byok:
        try:
            await meter_prompt(
                user_id=current_user.id,
                model=chosen_model,
                is_byok=False,
                byok_key=None,
            )
        except CreditSpendError as err:
            raise HTTPException(
                status_code=status.HTTP_402_PAYMENT_REQUIRED,
                detail=str(err) or "AI credits exhausted. Top up $6 for 500 credits or switch to a local BYOK key in bh.",
            )

    # 1. Verify project
    query = select(Project).where(Project.id == project_id, Project.owner_id == current_user.id)
    result = await db.execute(query)
    project = result.scalar_one_or_none()
    
    if not project or not project.workspace_path:
        raise HTTPException(status_code=404, detail="Project not found or workspace missing")

    # 2. Fetch past conversation history
    history_query = (
        select(Message)
        .where(Message.project_id == project_id)
        .order_by(Message.created_at.asc())
    )
    past_db_messages = (await db.execute(history_query)).scalars().all()

    # 3. Store new user message in DB
    user_msg = Message(
        project_id=project_id,
        role="user",
        content=request.message,
    )
    db.add(user_msg)
    await db.commit()

    # Build clean alternating history for the agent to avoid consecutive same-role ChatML corruption
    all_msgs = list(past_db_messages) + [user_msg]
    langchain_messages = []

    # Gather available uploaded assets from workspace and request
    asset_info_lines = []
    seen_asset_paths = set()
    if request.uploaded_assets:
        for a in request.uploaded_assets:
            if a.web_path not in seen_asset_paths:
                seen_asset_paths.add(a.web_path)
                asset_info_lines.append(f"- `{a.filename}` -> Web path: `{a.web_path}`")
    try:
        disk_uploads = Path(project.workspace_path) / "public" / "uploads"
        if disk_uploads.is_dir():
            for f in sorted(disk_uploads.iterdir(), key=lambda x: x.stat().st_mtime, reverse=True):
                web_p = f"/uploads/{f.name}"
                if f.is_file() and not f.name.startswith(".") and web_p not in seen_asset_paths:
                    seen_asset_paths.add(web_p)
                    asset_info_lines.append(f"- `{f.name}` -> Web path: `{web_p}`")
    except Exception:
        pass

    extra_user_context = ""
    if asset_info_lines:
        extra_user_context += (
            "\n\n[USER-UPLOADED ASSETS IN WORKSPACE `public/uploads/`]:\n"
            + "\n".join(asset_info_lines[:15])
            + "\n(To display or replace images with these assets in React, use `<img src=\"/uploads/...\" alt=\"...\" />`.)"
        )
    if request.target_element:
        el = request.target_element
        extra_user_context += (
            f"\n\n[USER TARGETED ELEMENT IN LIVE PREVIEW]:\n"
            f"- HTML Tag: <{el.tag}>\n"
            f"- Text Snippet: {el.text or '(empty)'}\n"
            f"- CSS Classes: {el.className or '(none)'}\n"
            f"- Element HTML: {el.html or el.selector or '(unspecified)'}\n"
            f"(Instruction: Focus your edits surgically on modifying this specific UI element or its component.)"
        )

    for msg in all_msgs:
        content = (msg.content or "").strip()
        if not content:
            continue
        if msg.role == "user":
            user_turn_content = content + (extra_user_context if msg == user_msg else "")
            if msg == user_msg and request.images:
                multi_content = [{"type": "text", "text": user_turn_content}]
                for img in request.images:
                    multi_content.append({"type": "image_url", "image_url": {"url": img}})
                langchain_messages.append(HumanMessage(content=multi_content))
            elif langchain_messages and isinstance(langchain_messages[-1], HumanMessage):
                # If there were multiple consecutive user prompts (e.g. unreplied or retried), use the latest
                langchain_messages[-1] = HumanMessage(content=user_turn_content)
            else:
                langchain_messages.append(HumanMessage(content=user_turn_content))
        elif msg.role == "assistant":
            if langchain_messages and isinstance(langchain_messages[-1], AIMessage):
                langchain_messages[-1] = AIMessage(content=langchain_messages[-1].content + "\n\n" + content)
            else:
                langchain_messages.append(AIMessage(content=content))

    # 4. Build graph for this workspace with smart model routing
    chosen_model = _select_optimal_model(request.model, request.message, len(past_db_messages))
    active_api_key = request.api_key
    active_base_url = request.base_url
    is_byok = bool(request.api_key or request.base_url)
    used_user_or_key = False

    # When the user didn't bring their own key (BYOK), fetch their dedicated provisioned OpenRouter key
    if not is_byok:
        or_key_info = await fetch_user_openrouter_key(current_user.id)
        if or_key_info and or_key_info.get("api_key"):
            active_api_key = or_key_info["api_key"]
            active_base_url = or_key_info.get("base_url") or "https://openrouter.ai/api/v1"
            used_user_or_key = True

    graph = build_graph(
        project.workspace_path,
        api_key=active_api_key,
        model=chosen_model,
        base_url=active_base_url,
        is_byok=is_byok,
    )
    
    # 5. Create SSE Stream generator
    async def event_generator():
        inputs = {"messages": langchain_messages, "workspace_path": project.workspace_path}
        assistant_text_chunks = []
        tool_activities = []
        
        try:
            # Send immediate ping & status so reverse proxies and browsers flush headers without waiting
            yield await sse_format({"type": "status", "content": "Thinking & planning steps..."})

            current_streaming_tool = None
            streaming_args_buffer = ""
            last_tool_progress_time = 0.0
            # Per-model-run stream masks + registry of runs that streamed tokens
            stream_masks: dict = {}
            streamed_runs: set = set()

            # Pump graph events through a queue so the SSE connection can emit
            # keepalive comments while GLM thinks for minutes on a single turn.
            # Without them, proxies/browsers drop the idle connection and the
            # user sees the stream "frozen".
            event_queue: asyncio.Queue = asyncio.Queue()

            async def _pump_events():
                try:
                    async for ev in graph.astream_events(
                        inputs, version="v2", config={"recursion_limit": 40}
                    ):
                        await event_queue.put(ev)
                except Exception as exc:
                    await event_queue.put(exc)
                finally:
                    await event_queue.put(None)

            producer = asyncio.create_task(_pump_events())
            try:
                while True:
                    try:
                        event = await asyncio.wait_for(event_queue.get(), timeout=15.0)
                    except asyncio.TimeoutError:
                        yield ": ping\n\n"
                        continue
                    if event is None:
                        break
                    if isinstance(event, Exception):
                        raise event
                    kind = event["event"]

                    # Streaming tokens from LLM
                    if kind == "on_chat_model_stream":
                        chunk = event["data"]["chunk"]
                        run_id = event.get("run_id", "")

                        # 1. Stream live reasoning / thoughts (GLM, DeepSeek R1, Nemotron, etc.)
                        reasoning = ""
                        if hasattr(chunk, "additional_kwargs") and chunk.additional_kwargs:
                            reasoning = chunk.additional_kwargs.get("reasoning_content", "") or ""

                        if reasoning:
                            clean_reasoning = redact_sensitive_tokens(reasoning)
                            yield await sse_format({"type": "reasoning", "content": clean_reasoning})

                        # 2. Stream standard content tokens (masking leaked
                        #    <tool_call>/<think> XML so raw markup never shows
                        #    in the chat panel)
                        if chunk.content:
                            text = chunk.content if isinstance(chunk.content, str) else str(chunk.content)
                            mask = stream_masks.setdefault(run_id, _StreamMask())
                            streamed_runs.add(run_id)
                            visible = mask.feed(text)
                            if visible:
                                clean_text = redact_sensitive_tokens(visible)
                                assistant_text_chunks.append(clean_text)
                                yield await sse_format({"type": "token", "content": clean_text})
                        elif hasattr(chunk, "tool_call_chunks") and chunk.tool_call_chunks:
                            for tc in chunk.tool_call_chunks:
                                name = tc.get("name") if isinstance(tc, dict) else getattr(tc, "name", None)
                                args_part = tc.get("args") if isinstance(tc, dict) else getattr(tc, "args", "")
                                if name:
                                    current_streaming_tool = name
                                    streaming_args_buffer = ""
                                    yield await sse_format({"type": "status", "content": f"Preparing {name}..."})

                                if args_part:
                                    streaming_args_buffer += args_part
                                    now = asyncio.get_event_loop().time()
                                    if now - last_tool_progress_time > 0.8:
                                        last_tool_progress_time = now
                                        match = re.search(r'"file_path"\s*:\s*"([^"]+)"', streaming_args_buffer)
                                        if match:
                                            target_file = match.group(1)
                                            yield await sse_format({
                                                "type": "status",
                                                "content": f"Writing {target_file} ({len(streaming_args_buffer)} chars)..."
                                            })
                                        elif current_streaming_tool:
                                            yield await sse_format({
                                                "type": "status",
                                                "content": f"Generating {current_streaming_tool} arguments ({len(streaming_args_buffer)} chars)..."
                                            })

                    # Catch non-streamed model output (e.g. mock LLM or non-streaming endpoints)
                    elif kind == "on_chat_model_end":
                        run_id = event.get("run_id", "")
                        mask = stream_masks.pop(run_id, None)
                        if mask is not None:
                            tail = mask.flush()
                            if tail:
                                clean_tail = redact_sensitive_tokens(tail)
                                assistant_text_chunks.append(clean_tail)
                                yield await sse_format({"type": "token", "content": clean_tail})
                        # Aggregate output is only used when this run streamed
                        # nothing (non-streaming endpoints); otherwise it would
                        # duplicate tokens or re-leak the XML the mask removed.
                        if run_id in streamed_runs:
                            continue
                        output = event["data"].get("output")
                        if output and hasattr(output, "content") and output.content:
                            text = output.content if isinstance(output.content, str) else str(output.content)
                            text = strip_leaked_blocks(text)
                            if text.strip():
                                clean_text = redact_sensitive_tokens(text)
                                assistant_text_chunks.append(clean_text)
                                yield await sse_format({"type": "token", "content": clean_text})

                    # Tool invocation started
                    elif kind == "on_tool_start":
                        tool_name = event.get("name", "tool")
                        tool_input = event["data"].get("input", {})

                        status_desc = f"Executing {tool_name}..."
                        if tool_name == "write_file":
                            status_desc = f"Saving {tool_input.get('file_path', 'file')}..."
                        elif tool_name == "edit_file":
                            status_desc = f"Modifying {tool_input.get('file_path', 'file')}..."
                        elif tool_name == "read_file":
                            status_desc = f"Reading {tool_input.get('file_path', 'file')}..."
                        elif tool_name == "list_files":
                            status_desc = "Scanning project files..."
                        elif tool_name == "read_sandbox_logs":
                            status_desc = "Checking application logs..."
                        elif tool_name == "inspect_database":
                            status_desc = "Inspecting database schema..."
                        elif tool_name == "execute_sql":
                            status_desc = "Executing SQL on database..."

                        tool_activities.append({"tool": tool_name, "input": tool_input, "status": "running"})
                        yield await sse_format({
                            "type": "tool_start",
                            "tool": tool_name,
                            "input": tool_input,
                            "content": status_desc
                        })

                    # Tool invocation finished
                    elif kind == "on_tool_end":
                        tool_name = event.get("name", "tool")
                        tool_output = event["data"].get("output")
                        output_text = tool_output.content if hasattr(tool_output, "content") else str(tool_output)
                        clean_output = redact_sensitive_tokens(output_text)
                        for act in reversed(tool_activities):
                            if act.get("tool") == tool_name and act.get("status") == "running":
                                act["status"] = "completed"
                                break
                        yield await sse_format({
                            "type": "tool_end",
                            "tool": tool_name,
                            "content": clean_output
                        })
                        yield await sse_format({
                            "type": "status",
                            "content": f"Completed {tool_name}. Applying next steps..."
                        })
            finally:
                # Ensure the background producer never outlives this response
                # (client disconnects, errors, normal completion alike).
                producer.cancel()
                try:
                    await producer
                except BaseException:
                    pass
                    
            final_content = redact_sensitive_tokens("".join(assistant_text_chunks).strip())
            if not final_content:
                if tool_activities:
                    final_content = "Done — the requested changes were applied."
                else:
                    final_content = (
                        "The model returned no visible response for this turn. "
                        "Please re-send your message — if it keeps happening, "
                        "check the configured model in **Settings > Configure LLM**."
                    )
                yield await sse_format({"type": "token", "content": final_content})

            # Save assistant message and snapshot to DB
            async with AsyncSessionLocal() as session:
                usage_totals = getattr(graph, "usage_totals", None) or {}
                prompt_tokens = int(usage_totals.get("prompt_tokens") or 0)
                completion_tokens = int(usage_totals.get("completion_tokens") or 0)
                has_usage = prompt_tokens or completion_tokens
                actual_model = usage_totals.get("actual_model") or chosen_model

                ai_msg = Message(
                    project_id=project_id,
                    role="assistant",
                    content=final_content,
                    tool_calls={"activities": tool_activities} if tool_activities else None,
                    token_usage=(
                        {"prompt_tokens": prompt_tokens, "completion_tokens": completion_tokens, "model": actual_model}
                        if has_usage
                        else None
                    ),
                )
                session.add(ai_msg)

                # Settle the platform credit spend with Blockhost (source of
                # truth). BYOK requests carry their own key and are never
                # metered. When a dedicated user OpenRouter key was used, sync
                # OpenRouter usage instead of double-billing via settle_spend.
                if used_user_or_key:
                    try:
                        sync_res = await sync_user_openrouter_usage(current_user.id)
                        if sync_res and sync_res.get("balance") is not None:
                            current_user.blockcoin_balance = int(sync_res["balance"])
                    except Exception as exc:
                        logger.warning("OpenRouter usage sync failed for user %s: %s", current_user.id, exc)
                elif not is_byok and has_usage:
                    try:
                        await settle_spend(
                            user_id=current_user.id,
                            model=actual_model,
                            prompt_tokens=prompt_tokens,
                            completion_tokens=completion_tokens,
                            idempotency_key=f"trivia-{uuid.uuid4().hex}",
                        )
                    except CreditSpendError as exc:
                        logger.warning("Credit settlement rejected for user %s: %s", current_user.id, exc)

                # Save a version checkpoint if files were touched. Identical
                # workspaces fingerprint the same, so no-change turns (plain
                # chat) stop piling up duplicate version rows.
                has_modifications = any(a.get("tool") in {"write_file", "edit_file", "delete_file"} for a in tool_activities)
                if has_modifications or not tool_activities:
                    try:
                        result = snapshot_store.create(str(project_id), project.workspace_path)
                    except (SnapshotCapError, OSError) as exc:
                        logger.warning("Snapshot skipped for project %s: %s", project_id, exc)
                    else:
                        latest_fingerprint = (
                            await session.execute(
                                select(Version.fingerprint)
                                .where(Version.project_id == project_id)
                                .order_by(Version.created_at.desc())
                                .limit(1)
                            )
                        ).scalar_one_or_none()
                        if latest_fingerprint != result.fingerprint:
                            session.add(
                                Version(
                                    project_id=project_id,
                                    blob_hash=result.blob_hash,
                                    fingerprint=result.fingerprint,
                                    file_count=result.file_count,
                                    payload_bytes=result.payload_bytes,
                                    message=request.message[:100],
                                )
                            )

                await session.commit()

            yield await sse_format({"type": "done"})
        except Exception as e:
            logger.exception(f"Chat streaming error for project {project_id}: {e}")
            err_str = str(e)
            
            # Formulate user-friendly diagnostic guidance
            if isinstance(e, GraphRecursionError):
                error_msg = (
                    "⚠️ **Agent stopped**: The model kept looping without completing the task "
                    "(typically it kept reasoning or repeating the same step without acting).\n\n"
                    "Try a smaller, more specific request, or switch models in **Settings > Configure LLM**."
                )
            elif "AuthenticationError" in type(e).__name__ or "401" in err_str:
                error_msg = (
                    "⚠️ **Authentication Failed**: The LLM API key was rejected by the provider (HTTP 401).\n\n"
                    "Please verify your API key in **Window > Configure LLM...** (or ⚙️ in the top bar)."
                )
            elif "ConnectionError" in type(e).__name__ or "Temporary failure in name resolution" in err_str:
                error_msg = (
                    "⚠️ **Connection Failed**: Unable to reach the LLM API server.\n\n"
                    "Please check your internet connection or custom Base URL in **Window > Configure LLM...**."
                )
            elif "RateLimitError" in type(e).__name__ or "429" in err_str:
                error_msg = (
                    "⚠️ **Rate Limit or Quota Exceeded**: Your LLM provider returned HTTP 429.\n\n"
                    "Please check your billing and quota limits on your provider's dashboard."
                )
            elif "Key limit exceeded" in err_str or "403" in err_str:
                error_msg = (
                    "⚠️ **Credit Balance Exhausted**: Your Blockhost credit limit has been reached.\n\n"
                    "Please top up your credits on Blockhost, or configure your personal API key in **Window > Configure LLM...**."
                )
            else:
                # Never echo raw exception text to the client — provider errors
                # can embed internal paths, model endpoints, or key fragments.
                # The full traceback is already logged server-side above.
                error_msg = (
                    "⚠️ **Agent Error**: Something went wrong while running the agent. "
                    "Please try again — if it keeps happening, check your LLM "
                    "configuration in **Settings > Configure LLM**."
                )

            if assistant_text_chunks:
                final_content = "".join(assistant_text_chunks).strip() + f"\n\n{error_msg}"
            else:
                final_content = error_msg

            # Stream error event to user (avoid duplicating as both token and error)
            yield await sse_format({"type": "error", "content": error_msg})

            # CRITICAL: Always persist assistant error message to DB so it doesn't vanish on fetchMessages()!
            try:
                async with AsyncSessionLocal() as session:
                    ai_msg = Message(
                        project_id=project_id,
                        role="assistant",
                        content=final_content,
                        tool_calls={"activities": tool_activities} if tool_activities else None
                    )
                    session.add(ai_msg)
                    await session.commit()
            except Exception as db_err:
                logger.error(f"Failed to persist error message to DB: {db_err}")

            yield await sse_format({"type": "done"})

    sse_headers = {
        "Content-Type": "text/event-stream",
        "Cache-Control": "no-cache, no-transform",
        "Connection": "keep-alive",
        "X-Accel-Buffering": "no",
    }
    return StreamingResponse(event_generator(), media_type="text/event-stream", headers=sse_headers)
