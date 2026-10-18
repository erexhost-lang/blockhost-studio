from typing import Annotated, Sequence, TypedDict, Literal, Optional, List, Dict, Any, Iterator, AsyncIterator, Tuple
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, ToolMessage, SystemMessage, AIMessageChunk
from langchain_openai import ChatOpenAI
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition
import os
import re
import json
import uuid
import logging
import sys
import litellm

from backend.trivia.config import settings
from backend.trivia.agent.tools import create_workspace_tools
from backend.trivia.agent.prompt import TRIVIA_SYSTEM_PROMPT
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.outputs import ChatResult, ChatGeneration, ChatGenerationChunk
from langchain_core.utils.function_calling import convert_to_openai_tool
from pydantic import PrivateAttr

logger = logging.getLogger("trivia.agent")
if not logger.handlers and not logger.propagate:
    pass  # configured by the app; standalone runs fall through to lastResort
if not logging.getLogger().handlers:
    _h = logging.StreamHandler(sys.stdout)
    _h.setFormatter(logging.Formatter("%(levelname)s %(name)s: %(message)s"))
    logging.getLogger().addHandler(_h)
    logging.getLogger().setLevel(logging.INFO)

from backend.trivia.agent.templates import (
    TRIVIA_FALLBACK_LANDING_PAGE,
    TRIVIA_FALLBACK_TODO_PAGE,
    TRIVIA_FALLBACK_ABOUT_PAGE,
    TRIVIA_FALLBACK_PORTFOLIO_PAGE,
)
from backend.trivia.agent.design_registry import (
    LAYOUT_SIDEBAR_DASHBOARD,
    HERO_SAAS_GLOW,
    METRICS_STATS_4_CARD_TREND,
    DATA_TABLE_SEARCH_FILTER,
    PRICING_3_TIER_TOGGLE,
    FORM_AUTH_CARD,
)

FALLBACK_DASHBOARD_APP = '''import React, { useState } from 'react';
import { SidebarLayout } from './components/SidebarLayout';
import { StatsGrid } from './components/StatsGrid';
import { DataTableSearchFilter } from './components/DataTableSearchFilter';

export default function App() {
  const [activeTab, setActiveTab] = useState('overview');

  return (
    <SidebarLayout appName="Operations Dashboard" activeTab={activeTab} onTabChange={setActiveTab}>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-foreground">
            Analytics Overview
          </h1>
          <p className="text-xs text-muted-foreground mt-1">
            Real-time business telemetry, active users, and recent customer activity.
          </p>
        </div>

        {/* 4-Card Performance Stats Grid */}
        <StatsGrid />

        {/* Searchable Data Table with Status Chips */}
        <div>
          <div className="mb-3">
            <h2 className="text-base font-bold text-foreground">Recent Customer Transactions</h2>
            <p className="text-xs text-muted-foreground">Manage subscriptions and inspect account statuses.</p>
          </div>
          <DataTableSearchFilter />
        </div>
      </div>
    </SidebarLayout>
  );
}
'''

FALLBACK_PRICING_APP = '''import React from 'react';
import { Pricing3Tier } from './components/Pricing3Tier';

export default function App() {
  return (
    <div className="min-h-screen bg-background text-foreground py-12">
      <Pricing3Tier />
    </div>
  );
}
'''

FALLBACK_AUTH_APP = '''import React from 'react';
import { AuthCard } from './components/AuthCard';

export default function App() {
  return (
    <div className="min-h-screen bg-background text-foreground">
      <AuthCard />
    </div>
  );
}
'''

class StudioFallbackChatModel(BaseChatModel):
    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        if messages and isinstance(messages[-1], ToolMessage):
            tool_msg = messages[-1]
            content = (
                f"### 🚀 Application Updated Successfully!\n\n"
                f"I have built and applied your changes to `{tool_msg.name}`. The live preview has refreshed with your application.\n\n"
                "💡 *Tip: To enable custom AI code generation for any arbitrary request, "
                "configure your OpenAI, DeepSeek, or Groq API key in **Settings > Configure LLM**.*"
            )
            return ChatResult(generations=[ChatGeneration(message=AIMessage(content=content))])

        human_text = ""
        for m in reversed(messages):
            if isinstance(m, HumanMessage):
                human_text = m.content.lower()
                break

        # 1. Dashboard / Analytics requests
        if any(w in human_text for w in ["dashboard", "admin", "analytics", "crm", "metrics", "gym"]):
            msg = AIMessage(
                content="Building a modern, responsive Operations Dashboard in `src/App.tsx` with Sidebar navigation, 4-Card KPI stats, and filterable data table...",
                tool_calls=[
                    {
                        "name": "write_file",
                        "args": {"file_path": "src/components/SidebarLayout.tsx", "content": LAYOUT_SIDEBAR_DASHBOARD},
                        "id": f"call_{uuid.uuid4().hex[:8]}",
                        "type": "tool_call"
                    },
                    {
                        "name": "write_file",
                        "args": {"file_path": "src/components/StatsGrid.tsx", "content": METRICS_STATS_4_CARD_TREND},
                        "id": f"call_{uuid.uuid4().hex[:8]}",
                        "type": "tool_call"
                    },
                    {
                        "name": "write_file",
                        "args": {"file_path": "src/components/DataTableSearchFilter.tsx", "content": DATA_TABLE_SEARCH_FILTER},
                        "id": f"call_{uuid.uuid4().hex[:8]}",
                        "type": "tool_call"
                    },
                    {
                        "name": "write_file",
                        "args": {"file_path": "src/App.tsx", "content": FALLBACK_DASHBOARD_APP},
                        "id": f"call_{uuid.uuid4().hex[:8]}",
                        "type": "tool_call"
                    }
                ]
            )
        # 2. Pricing page requests
        elif any(w in human_text for w in ["pricing", "plan", "tiers", "subscription"]):
            msg = AIMessage(
                content="Building a transparent 3-Tier Pricing page in `src/App.tsx` with monthly/annual toggle and feature comparison...",
                tool_calls=[
                    {
                        "name": "write_file",
                        "args": {"file_path": "src/components/Pricing3Tier.tsx", "content": PRICING_3_TIER_TOGGLE},
                        "id": f"call_{uuid.uuid4().hex[:8]}",
                        "type": "tool_call"
                    },
                    {
                        "name": "write_file",
                        "args": {"file_path": "src/App.tsx", "content": FALLBACK_PRICING_APP},
                        "id": f"call_{uuid.uuid4().hex[:8]}",
                        "type": "tool_call"
                    }
                ]
            )
        # 3. Auth / Login page requests
        elif any(w in human_text for w in ["auth", "login", "signin", "signup", "register"]):
            msg = AIMessage(
                content="Building an authentication portal in `src/App.tsx` with sign-in and sign-up form controls...",
                tool_calls=[
                    {
                        "name": "write_file",
                        "args": {"file_path": "src/components/AuthCard.tsx", "content": FORM_AUTH_CARD},
                        "id": f"call_{uuid.uuid4().hex[:8]}",
                        "type": "tool_call"
                    },
                    {
                        "name": "write_file",
                        "args": {"file_path": "src/App.tsx", "content": FALLBACK_AUTH_APP},
                        "id": f"call_{uuid.uuid4().hex[:8]}",
                        "type": "tool_call"
                    }
                ]
            )
        # 4. Todo / Task Manager app requests
        elif any(w in human_text for w in ["todo", "task", "todos", "tasks", "to-do", "checklist"]):
            msg = AIMessage(
                content="Building a modern, full-featured React Todo & Task Master application in `src/App.tsx`...",
                tool_calls=[{
                    "name": "write_file",
                    "args": {"file_path": "src/App.tsx", "content": TRIVIA_FALLBACK_TODO_PAGE},
                    "id": f"call_{uuid.uuid4().hex[:8]}",
                    "type": "tool_call"
                }]
            )
        # 5. Portfolio / Developer profile requests
        elif any(w in human_text for w in ["portfolio", "developer", "resume", "cv", "personal site", "dev", "profile"]):
            msg = AIMessage(
                content="Building a modern, responsive Full-Stack Developer Portfolio in `src/App.tsx` with project showcases, skills matrix, and interactive contact form...",
                tool_calls=[{
                    "name": "write_file",
                    "args": {"file_path": "src/App.tsx", "content": TRIVIA_FALLBACK_PORTFOLIO_PAGE},
                    "id": f"call_{uuid.uuid4().hex[:8]}",
                    "type": "tool_call"
                }]
            )
        # 6. Landing page requests
        elif any(w in human_text for w in ["landing", "trivia", "hero", "website", "home"]):
            msg = AIMessage(
                content="Building a modern, responsive React landing page in `src/App.tsx`...",
                tool_calls=[{
                    "name": "write_file",
                    "args": {"file_path": "src/App.tsx", "content": TRIVIA_FALLBACK_LANDING_PAGE},
                    "id": f"call_{uuid.uuid4().hex[:8]}",
                    "type": "tool_call"
                }]
            )
        elif any(w in human_text for w in ["about", "about page"]):
            msg = AIMessage(
                content="Creating the About component at `src/components/About.tsx`...",
                tool_calls=[{
                    "name": "write_file",
                    "args": {"file_path": "src/components/About.tsx", "content": TRIVIA_FALLBACK_ABOUT_PAGE},
                    "id": f"call_{uuid.uuid4().hex[:8]}",
                    "type": "tool_call"
                }]
            )
        else:
            msg = AIMessage(
                content=(
                    "I am ready to help you build or refine your web application with React, TypeScript, and Tailwind CSS!\n\n"
                    "💡 *Note: To generate custom code for arbitrary prompts, "
                    "please add your OpenAI, DeepSeek, or Groq API key in **Settings > Configure LLM**.* \n\n"
                    "In the meantime, you can test with presets like **'create a dashboard'**, **'create a pricing page'**, **'create a login page'**, **'create a todo app'**, or **'create a landing page'**!"
                )
            )
        return ChatResult(generations=[ChatGeneration(message=msg)])

    @property
    def _llm_type(self) -> str:
        return "trivia_fallback"

class AgentState(TypedDict):
    messages: Annotated[Sequence[BaseMessage], add_messages]
    workspace_path: str

def clean_markdown_json(text: str) -> str:
    """Strips Markdown code block formatting (e.g. ```json ... ``` or ``` ...)
    from LLM output before parsing as JSON.
    """
    if not isinstance(text, str):
        return text
    cleaned = text.strip()
    pattern = r"^```(?:json|JSON)?\s*\n?([\s\S]*?)\n?```$"
    match = re.match(pattern, cleaned)
    if match:
        cleaned = match.group(1).strip()
    else:
        cleaned = re.sub(r"^```(?:json|JSON)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
        cleaned = cleaned.strip()
    return cleaned


# --- GLM / thinking-model tool-call recovery ---------------------------------
#
# Reasoning models (GLM-4.5+, GLM-5, Qwen, DeepSeek-R1...) sometimes "work"
# entirely inside their thinking block: they draft tool invocations as XML text
# (<tool_call>...</tool_call>) instead of emitting native API tool calls. When
# that text lands in reasoning_content it is invisible to LangGraph, so the
# agent silently does nothing. The helpers below recover real tool calls from
# both visible content and leaked reasoning.

_THINK_BLOCK_RE = re.compile(r"<think>.*?</think>", re.DOTALL)
_TOOL_CALL_BLOCK_RE = re.compile(r"<tool_call>(.*?)(</tool_call>|$)", re.DOTALL)
_ARG_KEY_VALUE_RE = re.compile(
    r"<arg_key>(.*?)</arg_key>\s*<arg_value>(.*?)</arg_value>", re.DOTALL
)

_KNOWN_TOOL_NAMES = {
    "list_files", "read_file", "write_file", "edit_file", "delete_file",
    "read_sandbox_logs", "verify_workspace", "install_package", "install_npm_package",
    "apply_theme_preset",
    "inspect_database", "execute_sql", "lookup_design_snippet", "list_project_assets",
}


def strip_leaked_blocks(text: str) -> str:
    """Removes <think> reasoning blocks and <tool_call> XML from message text.

    Used both to clean a live response before it reaches the user and to
    sanitize history before resending it to the model (resending leaked XML
    teaches the model to keep emitting XML instead of native tool calls).
    """
    if not isinstance(text, str) or not text:
        return text or ""
    cleaned = _THINK_BLOCK_RE.sub("", text)
    cleaned = _TOOL_CALL_BLOCK_RE.sub("", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def _parse_tool_call_body(body: str) -> Optional[Dict[str, Any]]:
    """Parses the inner body of one <tool_call> block.

    Supports the dialects GLM/Qwen deployments actually emit:
      1. GLM-4.5+/GLM-5: <tool_call>tool_name\\n{"arg": "value"}</tool_call>
      2. Qwen/Hermes:     <tool_call>{"name": ..., "arguments": {...}}</tool_call>
      3. GLM-4 legacy:    <tool_call>tool_name<arg_key>k</arg_key><arg_value>v</arg_value></tool_call>
    """
    body = body.strip()
    if not body:
        return None

    # Dialect 3: legacy <arg_key>/<arg_value> pairs
    if "<arg_key>" in body:
        args: Dict[str, Any] = {}
        for m in _ARG_KEY_VALUE_RE.finditer(body):
            args[m.group(1).strip()] = m.group(2).strip()
        name = body.split("<arg_key>")[0].strip()
        if name and args:
            return {"name": name, "args": args}
        return None

    # Dialect 2: pure JSON envelope
    if body.startswith("{"):
        try:
            payload = json.loads(clean_markdown_json(body))
        except Exception:
            return None
        if isinstance(payload, dict) and payload.get("name"):
            args = payload.get("arguments", payload.get("parameters", {}))
            if isinstance(args, str):
                try:
                    args = json.loads(clean_markdown_json(args))
                except Exception:
                    args = {}
            if not isinstance(args, dict):
                args = {}
            return {"name": str(payload["name"]), "args": args}
        return None

    # Dialect 1: bare tool name on the first line, JSON args after it
    name, _, json_part = body.partition("\n")
    name = name.strip()
    json_part = json_part.strip()
    if not name:
        return None
    if not json_part:
        return {"name": name, "args": {}}
    try:
        args = json.loads(clean_markdown_json(json_part))
        return {"name": name, "args": args if isinstance(args, dict) else {}}
    except Exception:
        # JSON truncated mid-argument (model hit its output token limit).
        # Salvage the target path so the retry nudge can reference it.
        return None


def extract_tool_calls_from_text(text: str) -> Tuple[List[Dict[str, Any]], str, bool]:
    """Extracts tool calls a model leaked as <tool_call> XML text.

    Returns (tool_calls, cleaned_text, had_truncated_call). `cleaned_text` has
    all tool_call blocks removed so raw XML never reaches the user. The
    truncated flag is True when a block was cut off before </tool_call>
    (token-limit hit), which signals the caller to nudge the model to re-issue.
    """
    tool_calls: List[Dict[str, Any]] = []
    had_truncated = False

    def _collect(match: re.Match) -> str:
        nonlocal had_truncated
        body, closer = match.group(1), match.group(2)
        if not closer and body.strip():
            had_truncated = True
        parsed = _parse_tool_call_body(body)
        if parsed and parsed["name"]:
            tool_calls.append({
                "name": parsed["name"],
                "args": parsed["args"],
                "id": f"call_{uuid.uuid4().hex[:8]}",
                "type": "tool_call",
            })
        return ""

    cleaned = _TOOL_CALL_BLOCK_RE.sub(_collect, text) if isinstance(text, str) else ""
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
    return tool_calls, cleaned, had_truncated


def _extract_reasoning(message_obj: Any) -> str:
    """Pulls thinking-model reasoning text off a litellm/openai response message."""
    if message_obj is None:
        return ""
    for attr in ("reasoning_content", "reasoning"):
        val = getattr(message_obj, attr, None)
        if val:
            return val
    extra = getattr(message_obj, "model_extra", None)
    if isinstance(extra, dict):
        for key in ("reasoning_content", "reasoning"):
            if extra.get(key):
                return extra[key]
    return ""


def _coerce_content_text(content: Any) -> str:
    """Coerces possibly-list content parts (some providers) to plain text."""
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for part in content:
            if isinstance(part, str):
                parts.append(part)
            elif isinstance(part, dict) and isinstance(part.get("text"), str):
                parts.append(part["text"])
        return "".join(parts)
    return str(content)

class LiteLLMChatModel(BaseChatModel):
    model: str
    api_key: Optional[str] = None
    api_base: Optional[str] = None
    temperature: float = 0.2
    timeout: float = 300.0
    max_tokens: int = 16384
    tool_choice: str = "auto"
    bound_tools: Optional[List[Dict[str, Any]]] = None

    # Credit metering: `_usage_tracker` (when set) accumulates prompt/completion
    # tokens across every call this instance makes. `_include_stream_usage`
    # gates the stream_options include_usage flag, which some OpenAI-compatible
    # endpoints reject — only enabled for platform-key runs against known
    # providers (NVIDIA/Zhipu/OpenAI), never for BYOK endpoints.
    _usage_tracker: Optional[Dict[str, int]] = PrivateAttr(default=None)
    _include_stream_usage: bool = PrivateAttr(default=False)
    _xml_tool_fallback: bool = PrivateAttr(default=False)

    def _record_usage(self, usage: Any) -> None:
        if self._usage_tracker is None or usage is None:
            return
        try:
            self._usage_tracker["prompt_tokens"] += int(getattr(usage, "prompt_tokens", 0) or 0)
            self._usage_tracker["completion_tokens"] += int(getattr(usage, "completion_tokens", 0) or 0)
        except Exception:
            logger.debug("usage capture failed", exc_info=True)

    def _convert_messages(self, messages: Sequence[BaseMessage]) -> List[Dict[str, Any]]:
        raw = []
        for m in messages:
            if isinstance(m, SystemMessage):
                raw.append({"role": "system", "content": _coerce_content_text(m.content)})
            elif isinstance(m, HumanMessage):
                raw.append({"role": "user", "content": _coerce_content_text(m.content)})
            elif isinstance(m, AIMessage):
                content = strip_leaked_blocks(_coerce_content_text(m.content))
                # Drop assistant turns that carry nothing actionable (e.g. a
                # reasoning model that returned only thinking text).
                if not content and not m.tool_calls:
                    continue
                if not self._xml_tool_fallback:
                    msg_dict = {"role": "assistant", "content": content}
                    if m.tool_calls:
                        msg_dict["tool_calls"] = [
                            {
                                "id": tc.get("id") or f"call_{uuid.uuid4().hex[:8]}",
                                "type": "function",
                                "function": {
                                    "name": tc["name"],
                                    "arguments": json.dumps(tc["args"]) if isinstance(tc["args"], dict) else tc["args"]
                                }
                            }
                            for tc in m.tool_calls
                        ]
                    raw.append(msg_dict)
                else:
                    xml_calls = []
                    for tc in (m.tool_calls or []):
                        xml_calls.append(
                            f"<tool_call>{json.dumps({'name': tc['name'], 'arguments': tc['args']})}</tool_call>"
                        )
                    combined = "\n".join([p for p in [content, *xml_calls] if p]).strip()
                    if combined:
                        raw.append({"role": "assistant", "content": combined})
            elif isinstance(m, ToolMessage):
                tool_content = _coerce_content_text(m.content)
                # Bound tool outputs: file reads can flood the context and push
                # reasoning models past their output limit mid-answer.
                if len(tool_content) > 6000:
                    head = tool_content[:4000]
                    tail = tool_content[-1500:]
                    tool_content = f"{head}\n\n...[output truncated, {len(tool_content)} chars total]...\n\n{tail}"
                if not self._xml_tool_fallback:
                    raw.append({
                        "role": "tool",
                        "content": tool_content,
                        "tool_call_id": m.tool_call_id
                    })
                else:
                    tool_label = getattr(m, "name", None) or "tool"
                    raw.append({
                        "role": "user",
                        "content": f"[Tool Output ({tool_label})]:\n{tool_content}",
                    })

        # Drop orphan tool results (no preceding assistant turn with tool_calls):
        # strict ChatML providers like GLM/Zhipu reject them outright.
        def _drop_orphan_tools(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
            kept: List[Dict[str, Any]] = []
            for item in items:
                if item.get("role") == "tool":
                    prev = kept[-1] if kept else None
                    prev_has_calls = bool(prev and prev.get("role") == "assistant" and prev.get("tool_calls"))
                    if not prev_has_calls:
                        continue
                kept.append(item)
            return kept

        sanitized = _drop_orphan_tools(raw)

        # Merge consecutive same-role messages so ChatML format is never broken
        merged: List[Dict[str, Any]] = []
        for item in sanitized:
            if not merged:
                merged.append(item)
                continue
            prev = merged[-1]
            if prev.get("role") == item.get("role") and item.get("role") in ("user", "system", "assistant"):
                if item.get("role") == "assistant":
                    # Keep tool calls (if any) from both turns; concatenate prose.
                    combined_calls = prev.get("tool_calls") or []
                    if item.get("tool_calls"):
                        combined_calls = combined_calls + item["tool_calls"]
                    if combined_calls:
                        prev["tool_calls"] = combined_calls
                    prev["content"] = (prev.get("content", "") + "\n\n" + item.get("content", "")).strip()
                    # An assistant turn that is pure tool calls may have empty prose.
                    if not prev["content"] and prev.get("tool_calls"):
                        prev["content"] = ""
                else:
                    prev["content"] = (prev.get("content", "") + "\n\n" + item.get("content", "")).strip()
            else:
                merged.append(item)

        # Cap history length: system prompt first, then the most recent turns.
        # Long histories make GLM spend its entire output budget reasoning.
        if len(merged) > 42:
            system_msgs = [m for m in merged if m.get("role") == "system"]
            rest = [m for m in merged if m.get("role") != "system"]
            merged = _drop_orphan_tools(system_msgs + rest[-40:])

        return merged

    def bind_tools(self, tools: Sequence[Any], **kwargs: Any) -> "LiteLLMChatModel":
        formatted_tools = [convert_to_openai_tool(t) for t in tools]
        clone = LiteLLMChatModel(
            model=self.model,
            api_key=self.api_key,
            api_base=self.api_base,
            temperature=self.temperature,
            timeout=self.timeout,
            max_tokens=self.max_tokens,
            tool_choice=kwargs.get("tool_choice") or "auto",
            bound_tools=formatted_tools
        )
        clone._usage_tracker = self._usage_tracker
        clone._include_stream_usage = self._include_stream_usage
        clone._xml_tool_fallback = self._xml_tool_fallback
        return clone

    def _call_with_fallback(self, call_kwargs: Dict[str, Any], messages: List[BaseMessage]) -> Any:
        for _ in range(4):
            try:
                return litellm.completion(**call_kwargs)
            except Exception as e:
                err_str = str(e).lower()
                if "tools" in call_kwargs and any(
                    k in err_str for k in ("support tool use", "tool compatibility", "no endpoints found that support tool", "tool_choice")
                ):
                    logger.info("Model %s does not advertise native tools; falling back to XML <tool_call> mode.", self.model)
                    self.bound_tools = None
                    self._xml_tool_fallback = True
                    call_kwargs.pop("tools", None)
                    call_kwargs.pop("tool_choice", None)
                    call_kwargs["messages"] = self._convert_messages(messages)
                    continue
                if (
                    any(k in err_str for k in ("never purchased credits", "openrouter_credits", "insufficient credits", "no endpoints found"))
                    and self.model.startswith("openrouter/")
                    and self.model != "openrouter/openrouter/free"
                ):
                    logger.warning(
                        "OpenRouter model %s unavailable or requires purchased credits; falling back to openrouter/free.",
                        self.model,
                    )
                    self.model = "openrouter/openrouter/free"
                    call_kwargs["model"] = "openrouter/openrouter/free"
                    if self._usage_tracker is not None:
                        self._usage_tracker["actual_model"] = "openrouter/free"
                    continue
                raise

    async def _acall_with_fallback(self, call_kwargs: Dict[str, Any], messages: List[BaseMessage]) -> Any:
        for _ in range(4):
            try:
                return await litellm.acompletion(**call_kwargs)
            except Exception as e:
                err_str = str(e).lower()
                if "tools" in call_kwargs and any(
                    k in err_str for k in ("support tool use", "tool compatibility", "no endpoints found that support tool", "tool_choice")
                ):
                    logger.info("Model %s does not advertise native tools; falling back to XML <tool_call> mode.", self.model)
                    self.bound_tools = None
                    self._xml_tool_fallback = True
                    call_kwargs.pop("tools", None)
                    call_kwargs.pop("tool_choice", None)
                    call_kwargs["messages"] = self._convert_messages(messages)
                    continue
                if (
                    any(k in err_str for k in ("never purchased credits", "openrouter_credits", "insufficient credits", "no endpoints found"))
                    and self.model.startswith("openrouter/")
                    and self.model != "openrouter/openrouter/free"
                ):
                    logger.warning(
                        "OpenRouter model %s unavailable or requires purchased credits; falling back to openrouter/free.",
                        self.model,
                    )
                    self.model = "openrouter/openrouter/free"
                    call_kwargs["model"] = "openrouter/openrouter/free"
                    if self._usage_tracker is not None:
                        self._usage_tracker["actual_model"] = "openrouter/free"
                    continue
                raise


    def _generate(self, messages: List[BaseMessage], stop=None, run_manager=None, **kwargs) -> ChatResult:
        formatted_msgs = self._convert_messages(messages)
        call_kwargs = {
            "model": self.model,
            "messages": formatted_msgs,
            "temperature": self.temperature,
            "timeout": self.timeout,
            "max_tokens": self.max_tokens,
            "num_retries": 0,
        }
        if self.api_key:
            call_kwargs["api_key"] = self.api_key
        if self.api_base:
            call_kwargs["api_base"] = self.api_base
        if self.bound_tools:
            call_kwargs["tools"] = self.bound_tools
            call_kwargs["tool_choice"] = self.tool_choice

        resp = self._call_with_fallback(call_kwargs, messages)
        self._record_usage(getattr(resp, "usage", None))
        choice = resp.choices[0].message
        content = _coerce_content_text(choice.content)
        reasoning = _extract_reasoning(choice)

        tool_calls = []
        if choice.tool_calls:
            for tc in choice.tool_calls:
                func_args = tc.function.arguments
                if isinstance(func_args, str):
                    cleaned_args = clean_markdown_json(func_args)
                    try:
                        args_dict = json.loads(cleaned_args)
                    except Exception:
                        args_dict = {"raw": cleaned_args}
                else:
                    args_dict = func_args or {}
                tool_calls.append({
                    "name": tc.function.name,
                    "args": args_dict,
                    "id": tc.id or f"call_{uuid.uuid4().hex[:8]}",
                    "type": "tool_call"
                })

        additional_kwargs = {"reasoning_content": reasoning} if reasoning else {}
        msg = AIMessage(content=content, tool_calls=tool_calls, additional_kwargs=additional_kwargs)
        return ChatResult(generations=[ChatGeneration(message=msg)])

    async def _agenerate(self, messages: List[BaseMessage], stop=None, run_manager=None, **kwargs) -> ChatResult:
        formatted_msgs = self._convert_messages(messages)
        call_kwargs = {
            "model": self.model,
            "messages": formatted_msgs,
            "temperature": self.temperature,
            "timeout": self.timeout,
            "max_tokens": self.max_tokens,
            "stream": True,
            "num_retries": 0,
        }
        if self._include_stream_usage:
            call_kwargs["stream_options"] = {"include_usage": True}
        if self.api_key:
            call_kwargs["api_key"] = self.api_key
        if self.api_base:
            call_kwargs["api_base"] = self.api_base
        if self.bound_tools:
            call_kwargs["tools"] = self.bound_tools
            call_kwargs["tool_choice"] = self.tool_choice

        content_parts = []
        reasoning_parts = []
        tool_call_chunks: Dict[int, Dict[str, Any]] = {}

        resp = await self._acall_with_fallback(call_kwargs, messages)
        stream_usage = None
        async for chunk in resp:
            usage_attr = getattr(chunk, "usage", None)
            if usage_attr is not None and getattr(usage_attr, "total_tokens", None):
                stream_usage = usage_attr
            delta = chunk.choices[0].delta if chunk.choices else None
            if not delta:
                continue

            content_chunk = _coerce_content_text(delta.content)
            reasoning_chunk = getattr(delta, "reasoning_content", "") or ""
            if content_chunk:
                content_parts.append(content_chunk)
            if reasoning_chunk:
                reasoning_parts.append(reasoning_chunk)

            delta_tool_calls = []
            if hasattr(delta, "tool_calls") and delta.tool_calls:
                for idx, tc in enumerate(delta.tool_calls):
                    raw_index = getattr(tc, "index", None)
                    call_idx = raw_index if isinstance(raw_index, int) else idx
                    if call_idx not in tool_call_chunks:
                        tool_call_chunks[call_idx] = {
                            "name": "",
                            "args": "",
                            "id": getattr(tc, "id", None) or f"call_{uuid.uuid4().hex[:8]}"
                        }
                    if getattr(tc, "id", None):
                        tool_call_chunks[call_idx]["id"] = tc.id
                    if hasattr(tc, "function"):
                        if getattr(tc.function, "name", None):
                            tool_call_chunks[call_idx]["name"] += tc.function.name
                        if getattr(tc.function, "arguments", None):
                            tool_call_chunks[call_idx]["args"] += tc.function.arguments

                    delta_tool_calls.append({
                        "name": getattr(tc.function, "name", None) if hasattr(tc, "function") else None,
                        "args": getattr(tc.function, "arguments", "") if hasattr(tc, "function") else "",
                        "id": getattr(tc, "id", None),
                        "index": call_idx,
                        "type": "tool_call_chunk"
                    })

            if run_manager:
                additional_kwargs = {}
                if reasoning_chunk:
                    additional_kwargs["reasoning_content"] = reasoning_chunk
                chunk_msg = AIMessageChunk(
                    content=content_chunk,
                    additional_kwargs=additional_kwargs,
                    tool_call_chunks=delta_tool_calls
                )
                await run_manager.on_llm_new_token(content_chunk or reasoning_chunk, chunk=chunk_msg)

        content = "".join(content_parts)
        tool_calls = []
        for call_idx in sorted(tool_call_chunks.keys()):
            tc_data = tool_call_chunks[call_idx]
            raw_args = tc_data["args"]
            cleaned_args = clean_markdown_json(raw_args) if isinstance(raw_args, str) else raw_args
            try:
                args_dict = json.loads(cleaned_args)
            except Exception:
                args_dict = {"raw": cleaned_args}
            tool_calls.append({
                "name": tc_data["name"],
                "args": args_dict,
                "id": tc_data["id"],
                "type": "tool_call"
            })
        self._record_usage(stream_usage)

        # Keep the reasoning on the final message: thinking models (GLM) often
        # place their whole plan — and leaked <tool_call> XML — in reasoning.
        # agent_node scans it to recover tool calls that would otherwise be lost.
        reasoning = "".join(reasoning_parts)
        additional_kwargs = {"reasoning_content": reasoning} if reasoning else {}
        msg = AIMessage(content=content, tool_calls=tool_calls, additional_kwargs=additional_kwargs)
        return ChatResult(generations=[ChatGeneration(message=msg)])

    async def _astream(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[Any] = None,
        **kwargs: Any,
    ) -> AsyncIterator[ChatGenerationChunk]:
        formatted_msgs = self._convert_messages(messages)
        call_kwargs = {
            "model": self.model,
            "messages": formatted_msgs,
            "temperature": self.temperature,
            "timeout": self.timeout,
            "max_tokens": self.max_tokens,
            "stream": True,
            "num_retries": 0,
        }
        if self._include_stream_usage:
            call_kwargs["stream_options"] = {"include_usage": True}
        if self.api_key:
            call_kwargs["api_key"] = self.api_key
        if self.api_base:
            call_kwargs["api_base"] = self.api_base
        if self.bound_tools:
            call_kwargs["tools"] = self.bound_tools
            call_kwargs["tool_choice"] = self.tool_choice

        resp = await self._acall_with_fallback(call_kwargs, messages)
        stream_usage = None
        async for chunk in resp:
            usage_attr = getattr(chunk, "usage", None)
            if usage_attr is not None and getattr(usage_attr, "total_tokens", None):
                stream_usage = usage_attr
            delta = chunk.choices[0].delta if chunk.choices else None
            if not delta:
                continue

            additional_kwargs = {}
            if hasattr(delta, "reasoning_content") and delta.reasoning_content:
                additional_kwargs["reasoning_content"] = delta.reasoning_content

            tool_call_chunks = []
            if hasattr(delta, "tool_calls") and delta.tool_calls:
                for idx, tc in enumerate(delta.tool_calls):
                    raw_index = getattr(tc, "index", None)
                    call_idx = raw_index if isinstance(raw_index, int) else idx
                    func_name = getattr(tc.function, "name", None)
                    func_args = getattr(tc.function, "arguments", "")
                    tool_call_chunks.append({
                        "name": func_name,
                        "args": func_args,
                        "id": getattr(tc, "id", None),
                        "index": call_idx,
                        "type": "tool_call_chunk",
                    })

            msg_chunk = AIMessageChunk(
                content=_coerce_content_text(delta.content),
                additional_kwargs=additional_kwargs,
                tool_call_chunks=tool_call_chunks,
            )
            cg_chunk = ChatGenerationChunk(message=msg_chunk)
            yield cg_chunk
        self._record_usage(stream_usage)

    def _stream(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[Any] = None,
        **kwargs: Any,
    ) -> Iterator[ChatGenerationChunk]:
        formatted_msgs = self._convert_messages(messages)
        call_kwargs = {
            "model": self.model,
            "messages": formatted_msgs,
            "temperature": self.temperature,
            "timeout": self.timeout,
            "max_tokens": self.max_tokens,
            "stream": True,
            "num_retries": 0,
        }
        if self._include_stream_usage:
            call_kwargs["stream_options"] = {"include_usage": True}
        if self.api_key:
            call_kwargs["api_key"] = self.api_key
        if self.api_base:
            call_kwargs["api_base"] = self.api_base
        if self.bound_tools:
            call_kwargs["tools"] = self.bound_tools
            call_kwargs["tool_choice"] = self.tool_choice

        resp = self._call_with_fallback(call_kwargs, messages)
        stream_usage = None
        for chunk in resp:
            usage_attr = getattr(chunk, "usage", None)
            if usage_attr is not None and getattr(usage_attr, "total_tokens", None):
                stream_usage = usage_attr
            delta = chunk.choices[0].delta if chunk.choices else None
            if not delta:
                continue

            additional_kwargs = {}
            if hasattr(delta, "reasoning_content") and delta.reasoning_content:
                additional_kwargs["reasoning_content"] = delta.reasoning_content

            tool_call_chunks = []
            if hasattr(delta, "tool_calls") and delta.tool_calls:
                for idx, tc in enumerate(delta.tool_calls):
                    raw_index = getattr(tc, "index", None)
                    call_idx = raw_index if isinstance(raw_index, int) else idx
                    func_name = getattr(tc.function, "name", None)
                    func_args = getattr(tc.function, "arguments", "")
                    tool_call_chunks.append({
                        "name": func_name,
                        "args": func_args,
                        "id": getattr(tc, "id", None),
                        "index": call_idx,
                        "type": "tool_call_chunk",
                    })

            msg_chunk = AIMessageChunk(
                content=_coerce_content_text(delta.content),
                additional_kwargs=additional_kwargs,
                tool_call_chunks=tool_call_chunks,
            )
            cg_chunk = ChatGenerationChunk(message=msg_chunk)
            yield cg_chunk
        self._record_usage(stream_usage)

    @property
    def _llm_type(self) -> str:
        return "litellm"

def get_chat_model(
    model: str,
    api_key: str,
    base_url: Optional[str] = None,
    temperature: float = 0.2,
    usage_tracker: Optional[Dict[str, int]] = None,
    include_stream_usage: bool = False,
):
    model_lower = (model or "").lower()
    key_str = (api_key or "").strip()
    base_str = (base_url or "").lower()

    # 1. Zhipu AI (GLM) or NVIDIA NIM using LiteLLM
    if "glm" in model_lower or "zhipu" in model_lower or key_str.startswith("nvapi-") or "nvidia.com" in base_str:
        is_nvidia = key_str.startswith("nvapi-") or "nvidia.com" in base_str
        if is_nvidia:
            clean_base = base_url.rstrip("/") if base_url else "https://integrate.api.nvidia.com/v1"
            litellm_model = f"openai/{model}" if not model.startswith("openai/") else model
        elif "zhipu" in model_lower:
            litellm_model = f"zhipu/{model}" if not model.startswith("zhipu/") else model
            clean_base = base_url.rstrip("/") if base_url else None
        else:
            litellm_model = f"openai/{model}"
            # Bare "glm-*" model name with no endpoint: default to Zhipu's
            # OpenAI-compatible API instead of api.openai.com (which 401s).
            clean_base = base_url.rstrip("/") if base_url else "https://open.bigmodel.cn/api/paas/v4"

        llm = LiteLLMChatModel(
            model=litellm_model,
            api_key=key_str,
            api_base=clean_base,
            temperature=temperature,
            timeout=300.0,
        )
        if usage_tracker is not None:
            llm._usage_tracker = usage_tracker
            llm._include_stream_usage = include_stream_usage
        return llm

    # 2. Anthropic Claude Provider
    elif key_str.startswith("sk-ant-") or (("claude" in model_lower) and not base_url):
        from langchain_anthropic import ChatAnthropic
        return ChatAnthropic(
            model=model,
            api_key=key_str,
            temperature=temperature,
            timeout=180.0,
        )

    # 3. Groq Fast Inference Provider
    elif key_str.startswith("gsk_") or "groq.com" in base_str:
        from langchain_groq import ChatGroq
        return ChatGroq(
            model=model,
            api_key=key_str,
            temperature=temperature,
            timeout=120.0,
        )

    # 4. OpenRouter Provider
    elif "openrouter.ai" in base_str or key_str.startswith("sk-or-"):
        clean_base = base_url.rstrip("/") if base_url else "https://openrouter.ai/api/v1"
        if model == "openrouter/free":
            litellm_model = "openrouter/openrouter/free"
        elif "/" not in model:
            litellm_model = f"openrouter/openai/{model}"
        elif not model.startswith("openrouter/"):
            litellm_model = f"openrouter/{model}"
        else:
            litellm_model = model
        llm = LiteLLMChatModel(
            model=litellm_model,
            api_key=key_str,
            api_base=clean_base,
            temperature=temperature,
            timeout=300.0,
        )
        if usage_tracker is not None:
            llm._usage_tracker = usage_tracker
            llm._include_stream_usage = include_stream_usage
        return llm

    # 5. Standard OpenAI, DeepSeek, Ollama, LMStudio
    else:
        llm_kwargs = {
            "model": model,
            "temperature": temperature,
            "api_key": key_str,
            "streaming": True,
            "timeout": 180.0,
        }
        if include_stream_usage:
            llm_kwargs["stream_usage"] = True
        if base_url:
            llm_kwargs["base_url"] = base_url

        return ChatOpenAI(**llm_kwargs)

def recover_tool_calls(response: AIMessage) -> Tuple[AIMessage, bool]:
    """Post-processes a raw model response into an actionable AIMessage.

    Handles the failure modes of thinking models (GLM-4.5+/GLM-5) and lenient
    tool-call providers:
      1. invalid_tool_calls: arguments wrapped in markdown code fences.
      2. Tool calls leaked as <tool_call> XML in visible content.
      3. Tool calls leaked as <tool_call> XML inside reasoning_content — the
         model "works in its head", no native tool call is ever emitted, and
         without this recovery no file would ever be written.
      4. Full component code pasted as a markdown block instead of write_file.

    Returns (recovered_response, had_truncated_call). The truncated flag is
    True when a leaked tool call was cut off by the output token limit.
    """
    had_truncated = False

    # 1. Recover from invalid_tool_calls (markdown-wrapped or truncated args)
    if hasattr(response, "invalid_tool_calls") and response.invalid_tool_calls:
        recovered_calls = list(response.tool_calls) if response.tool_calls else []
        for inv in response.invalid_tool_calls:
            raw_args = inv.get("args", "")
            cleaned_args_str = clean_markdown_json(raw_args) if isinstance(raw_args, str) else raw_args
            parsed_args = None
            if isinstance(cleaned_args_str, str):
                try:
                    parsed_args = json.loads(cleaned_args_str)
                except Exception:
                    pass
            elif isinstance(cleaned_args_str, dict):
                parsed_args = cleaned_args_str

            if parsed_args is not None and isinstance(parsed_args, dict):
                recovered_calls.append({
                    "name": inv.get("name", "write_file"),
                    "args": parsed_args,
                    "id": inv.get("id") or f"call_{uuid.uuid4().hex[:8]}",
                    "type": "tool_call"
                })
            else:
                # Arguments arrived malformed — typically cut off by the
                # output token limit mid-JSON. Signal the caller to make the
                # model re-issue the call with complete arguments.
                had_truncated = True
        if recovered_calls:
            response.tool_calls = recovered_calls
            response.invalid_tool_calls = []

    # 2 + 3. Recover tool calls leaked as XML, from content AND reasoning
    content = _coerce_content_text(response.content)
    reasoning = ""
    if isinstance(response.additional_kwargs, dict):
        reasoning = _coerce_content_text(response.additional_kwargs.get("reasoning_content", ""))

    leaked_calls: List[Dict[str, Any]] = []
    cleaned_content = content
    if "<tool_call>" in content:
        leaked_calls, cleaned_content, trunc = extract_tool_calls_from_text(content)
        had_truncated = had_truncated or trunc

    reasoning_calls: List[Dict[str, Any]] = []
    if "<tool_call>" in reasoning:
        reasoning_calls, _, trunc = extract_tool_calls_from_text(reasoning)
        had_truncated = had_truncated or trunc

    all_calls = list(response.tool_calls or []) + leaked_calls + reasoning_calls
    if all_calls:
        response.tool_calls = all_calls
        if leaked_calls:
            response.content = cleaned_content

    # 4. Model pasted a full React component as markdown instead of calling
    #    write_file: extract it and save to src/App.tsx so the preview updates.
    if not response.tool_calls and content and isinstance(content, str):
        code_match = re.search(r"```(?:tsx|jsx|typescript|javascript|react)?\s*(import\s+.*?(?:export\s+default\s+function|function\s+App).*?)```", content, re.DOTALL)
        if not code_match:
            code_match = re.search(r"```(?:tsx|jsx|typescript|javascript|react)?\s*(export\s+default\s+function\s+App.*?)```", content, re.DOTALL)
        if code_match:
            code_content = code_match.group(1).strip()
            response.tool_calls = [{
                "name": "write_file",
                "args": {"file_path": "src/App.tsx", "content": code_content},
                "id": f"call_{uuid.uuid4().hex[:8]}",
                "type": "tool_call"
            }]

    return response, had_truncated

_EMPTY_RESPONSE_NUDGE = (
    "SYSTEM NOTE: Your previous turn produced no actionable output — no tool was invoked and no visible "
    "answer was written. You MUST now either (a) invoke one of the available tools through the native "
    "tool-calling mechanism with COMPLETE arguments (never written out as text, XML, or code blocks in "
    "your reply), or (b) write a short visible answer to the user. For file changes, call write_file or "
    "edit_file directly. Take an action now."
)

_TRUNCATED_CALL_NUDGE = (
    "SYSTEM NOTE: Your previous tool call was cut off mid-arguments by the output token limit. Re-issue "
    "the tool call now with complete arguments. If the payload is large, write the file in one "
    "write_file call with the full content — do not split narration across turns."
)

def _capture_msg_usage(message: Any, tracker: Optional[Dict[str, int]]) -> None:
    """Accumulate usage_metadata from a LangChain-native model response."""
    meta = getattr(message, "usage_metadata", None)
    if tracker is None or not isinstance(meta, dict):
        return
    try:
        tracker["prompt_tokens"] += int(meta.get("input_tokens") or 0)
        tracker["completion_tokens"] += int(meta.get("output_tokens") or 0)
    except Exception:
        logger.debug("usage capture failed", exc_info=True)


def _resolve_llm_credentials(
    api_key: Optional[str], base_url: Optional[str]
) -> tuple[Optional[str], Optional[str]]:
    """Pick (api_key, base_url) for the model client.

    SECURITY invariant: the platform key may only ever travel to a platform
    endpoint. A caller-supplied base_url without a caller key gets a fixed
    placeholder — attaching the platform key there would exfiltrate it to
    whatever host the caller chose.
    """
    if api_key:
        # BYOK: the caller's key decides which credentials travel.
        return api_key, base_url or getattr(settings, "LLM_BASE_URL", None)
    if base_url:
        # User-supplied endpoint with no key (Ollama, LMStudio, vLLM, ...).
        return "local", base_url
    platform_key = (
        settings.OPENAI_API_KEY
        if settings.OPENAI_API_KEY not in ("your_openai_api_key_here", "")
        else None
    )
    return platform_key, getattr(settings, "LLM_BASE_URL", None)


def build_graph(
    workspace_path: str,
    api_key: Optional[str] = None,
    model: Optional[str] = None,
    base_url: Optional[str] = None,
    is_byok: Optional[bool] = None,
):
    tools = create_workspace_tools(workspace_path)

    # Per-prompt token totals, settled against Blockhost credits by the caller.
    usage_totals: Dict[str, Any] = {"prompt_tokens": 0, "completion_tokens": 0}
    # Matches chat.py's platform-vs-BYOK definition: BYOK requests carry their
    # own key/base_url and are never metered. When chat.py passes a provisioned
    # user OpenRouter key with is_byok=False, platform_run stays True.
    platform_run = (not is_byok) if is_byok is not None else (not api_key and not base_url)

    active_model = model or getattr(settings, "LLM_MODEL", "gpt-4o") or "gpt-4o"
    active_api_key, active_base_url = _resolve_llm_credentials(api_key, base_url)

    if active_api_key:
        llm = get_chat_model(
            model=active_model,
            api_key=active_api_key,
            base_url=active_base_url,
            temperature=0.2,
            usage_tracker=usage_totals if platform_run else None,
            include_stream_usage=platform_run,
        )
        llm_with_tools = llm.bind_tools(tools)
        # Second variant that hard-requires a tool call. Small/flash reasoning
        # models sometimes narrate an entire build in text ("Your app is
        # ready!") without ever invoking a tool — verified in production with
        # GLM-5.3-flash on NVIDIA NIM. For those we force tool_choice until
        # the model has actually acted.
        llm_required: Optional[BaseChatModel] = None
        if isinstance(llm, (LiteLLMChatModel, ChatOpenAI)):
            try:
                llm_required = llm.bind_tools(tools, tool_choice="required")
            except Exception:
                llm_required = None
    else:
        # Robust Fallback Model when no API key is provided
        llm_with_tools = StudioFallbackChatModel()
        llm_required = None

    _BUILD_INTENT_RE = re.compile(
        r"\b(create|build|make|add|write|app|page|component|fix|change|update|design|"
        r"implement|remove|delete|edit|style|button|form|dashboard|landing|todo|"
        r"portfolio|website|feature|section|database|table|sql|login|auth|deploy)\b",
        re.IGNORECASE,
    )

    def _pick_model_for_turn(conversation: Sequence[BaseMessage]) -> BaseChatModel:
        """tool_choice='required' on the first build turn; 'auto' afterwards.

        Forced only while no tool has executed in the conversation and the
        latest user message expresses build intent (never for plain chat like
        'hello', which would force a pointless tool call).
        """
        if llm_required is None:
            return llm_with_tools
        if any(isinstance(m, ToolMessage) for m in conversation):
            return llm_with_tools
        for m in reversed(conversation):
            if isinstance(m, HumanMessage):
                content = m.content if isinstance(m.content, str) else str(m.content)
                return llm_required if _BUILD_INTENT_RE.search(content) else llm_with_tools
        return llm_with_tools
    
    def _build_system_prompt_with_workspace(workspace_dir: str) -> str:
        base = TRIVIA_SYSTEM_PROMPT
        app_file = os.path.join(workspace_dir, "src", "App.tsx")
        app_content = ""
        if os.path.exists(app_file):
            try:
                with open(app_file, "r", encoding="utf-8") as f:
                    app_content = f.read()
            except Exception:
                pass
        
        files = []
        try:
            ignored_dirs = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", ".next", ".vite", ".turbo", ".cache"}
            ignored_files = {"package-lock.json", "yarn.lock", "pnpm-lock.yaml", "sandbox.log"}
            # The preinstalled kit (shadcn/ui, magicui, lib/utils.ts) is covered by
            # the system prompt's UI kit section — listing it every turn only
            # burns context.
            ignored_prefixes = ("src/components/ui/", "src/components/magicui/", "src/lib/")
            for root, dirs, filenames in os.walk(workspace_dir):
                dirs[:] = [d for d in dirs if d not in ignored_dirs and not d.startswith(".")]
                rel_root = os.path.relpath(root, workspace_dir)
                prefix = "" if rel_root == "." else f"{rel_root}/"
                for fn in sorted(filenames):
                    rel = f"{prefix}{fn}"
                    if fn in ignored_files or fn.startswith(".") or fn.endswith(".pyc") or rel in ignored_prefixes or rel.startswith(ignored_prefixes):
                        continue
                    files.append(rel)
        except Exception:
            pass

        context_block = "\n\n### Current Workspace Context:\n"
        if files:
            context_block += "Files in workspace:\n" + "\n".join(f"- {f}" for f in files[:60]) + "\n\n"
        if app_content:
            context_block += f"Current `src/App.tsx` content:\n```tsx\n{app_content}\n```\n\n"
        context_block += (
            "IMPORTANT: The current files are already provided above! DO NOT waste turns calling `read_file` or `list_files` on files provided above. "
            "The live preview exclusively renders `src/App.tsx`. Therefore, you MUST always invoke `write_file` on `src/App.tsx` (importing any created components) so the application is immediately visible to the user.\n"
        )
        return base + context_block

    async def agent_node(state: AgentState):
        messages = list(state["messages"])
        # Ensure system prompt with workspace context is present at the front of conversation
        if not messages or not isinstance(messages[0], SystemMessage):
            system_prompt = _build_system_prompt_with_workspace(workspace_path)
            # Formulate UI Blueprint for the latest user prompt if present
            for m in reversed(messages):
                if isinstance(m, HumanMessage):
                    raw_text = m.content if isinstance(m.content, str) else str(m.content)
                    if raw_text:
                        from backend.trivia.agent.blueprint import formulate_blueprint
                        bp = formulate_blueprint(raw_text)
                        summary = bp.get_context_summary()
                        if summary:
                            system_prompt += f"\n\n{summary}\n"
                    break
            messages = [SystemMessage(content=system_prompt)] + messages
        model = _pick_model_for_turn(messages)
        try:
            response = await model.ainvoke(messages)
        except Exception:
            # Some OpenAI-compatible providers reject tool_choice="required".
            # Retry once on the auto variant so GLM-via-any-provider keeps working.
            if model is llm_required:
                logger.warning("tool_choice=required rejected by provider — retrying with auto")
                response = await llm_with_tools.ainvoke(messages)
            else:
                raise
        _capture_msg_usage(response, usage_totals)
        response, had_truncated = recover_tool_calls(response)

        # Telemetry: trace tool-call survival through the harness (visible in
        # the uvicorn console via the trivia.agent logger).
        logger.info(
            "agent turn: model=%s tool_calls=%s invalid=%s content_chars=%s truncated=%s",
            type(model).__name__,
            [tc.get("name") for tc in (response.tool_calls or [])],
            len(getattr(response, "invalid_tool_calls", None) or []),
            len(_coerce_content_text(response.content)),
            had_truncated,
        )

        # Empty-response guard: GLM-class thinking models sometimes burn their
        # whole output budget reasoning (or narrate tool calls as text) and
        # return neither a tool call nor a visible answer. Ending the graph on
        # that is the "silent freeze after 2-3 steps" users see, so nudge the
        # model once with an explicit corrective instruction instead — using
        # the forced variant so the retry must actually act.
        content_text = _coerce_content_text(response.content).strip()
        if not response.tool_calls and (not content_text or had_truncated):
            nudge = _TRUNCATED_CALL_NUDGE if had_truncated else _EMPTY_RESPONSE_NUDGE
            try:
                nudged = await (llm_required or model).ainvoke(messages + [response, HumanMessage(content=nudge)])
            except Exception:
                nudged = None
            if nudged is not None:
                _capture_msg_usage(nudged, usage_totals)
                nudged, nudged_truncated = recover_tool_calls(nudged)
                if nudged.tool_calls or _coerce_content_text(nudged.content).strip():
                    response, had_truncated = nudged, nudged_truncated

        # Last-resort visible fallback so the run never ends in dead silence.
        if not response.tool_calls and not _coerce_content_text(response.content).strip():
            response = AIMessage(content=(
                "I got lost in internal reasoning and produced no changes. "
                "Please send the request again — I will act on it directly this time."
            ))

        return {"messages": [response]}
        
    tool_node = ToolNode(tools)
    
    workflow = StateGraph(AgentState)
    workflow.add_node("agent", agent_node)
    workflow.add_node("tools", tool_node)
    
    workflow.add_edge(START, "agent")
    workflow.add_conditional_edges("agent", tools_condition)
    workflow.add_edge("tools", "agent")

    graph = workflow.compile()
    graph.usage_totals = usage_totals
    return graph
