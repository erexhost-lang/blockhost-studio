"""Regression tests for the GLM / thinking-model agent harness.

Covers the failure modes seen in production with GLM-class models:
  - tool calls leaked as <tool_call> XML in content or reasoning_content
  - the three XML dialects (GLM-4.5+, Qwen/Hermes JSON, GLM-4 arg_key)
  - tool calls truncated by the output token limit
  - history sanitization (leaked XML re-sent to the model, orphan tool
    messages, oversized tool outputs)
  - SSE stream masking of leaked XML
  - end-to-end graph run on the fallback (no-API-key) path
"""
import asyncio
import json
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import pytest
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

from backend.trivia.agent import graph as graph_mod
from backend.trivia.api.chat import _StreamMask


# --- strip_leaked_blocks ------------------------------------------------------

def test_strip_leaked_blocks_removes_tool_call_xml_and_think():
    text = 'Sure! <tool_call>write_file<arg_key>file_path</arg_key><arg_value>a.tsx</arg_value></tool_call> Done.'
    assert graph_mod.strip_leaked_blocks(text) == "Sure!  Done."


def test_strip_leaked_blocks_handles_think_blocks():
    text = "<think>internal plan</think>Visible answer."
    assert graph_mod.strip_leaked_blocks(text) == "Visible answer."


# --- extract_tool_calls_from_text: three dialects -----------------------------

def test_extract_glm45_dialect_name_then_json():
    text = (
        'Building now: <tool_call>write_file\n'
        '{"file_path": "src/App.tsx", "content": "export default function App() {}"}'
        "</tool_call>"
    )
    calls, cleaned, truncated = graph_mod.extract_tool_calls_from_text(text)
    assert truncated is False
    assert len(calls) == 1
    assert calls[0]["name"] == "write_file"
    assert calls[0]["args"]["file_path"] == "src/App.tsx"
    assert "<tool_call>" not in cleaned


def test_extract_qwen_json_envelope_dialect():
    text = (
        '<tool_call>{"name": "edit_file", "arguments": '
        '{"file_path": "src/a.tsx", "search_block": "x", "replace_block": "y"}}</tool_call>'
    )
    calls, _, truncated = graph_mod.extract_tool_calls_from_text(text)
    assert truncated is False
    assert calls[0]["name"] == "edit_file"
    assert calls[0]["args"]["replace_block"] == "y"


def test_extract_legacy_arg_key_dialect():
    text = (
        "<tool_call>write_file"
        "<arg_key>file_path</arg_key><arg_value>src/App.tsx</arg_value>"
        "<arg_key>content</arg_key><arg_value>hello</arg_value>"
        "</tool_call>"
    )
    calls, cleaned, truncated = graph_mod.extract_tool_calls_from_text(text)
    assert truncated is False
    assert calls[0]["name"] == "write_file"
    assert calls[0]["args"] == {"file_path": "src/App.tsx", "content": "hello"}
    assert "<tool_call>" not in cleaned


def test_extract_truncated_call_reports_and_drops():
    text = '<tool_call>write_file\n{"file_path": "src/App.tsx", "content": "hel'
    calls, _, truncated = graph_mod.extract_tool_calls_from_text(text)
    assert truncated is True
    assert calls == []


def test_extract_multiple_calls():
    text = (
        '<tool_call>write_file\n{"file_path": "a.tsx", "content": "A"}</tool_call>'
        '<tool_call>write_file\n{"file_path": "b.tsx", "content": "B"}</tool_call>'
    )
    calls, cleaned, _ = graph_mod.extract_tool_calls_from_text(text)
    assert [c["args"]["file_path"] for c in calls] == ["a.tsx", "b.tsx"]
    assert cleaned == ""


# --- recover_tool_calls -------------------------------------------------------

def test_recover_tool_calls_from_reasoning_content():
    """The core GLM bug: model 'works' inside its thinking block only."""
    msg = AIMessage(
        content="",
        additional_kwargs={
            "reasoning_content": (
                "I should create the file. "
                '<tool_call>write_file\n{"file_path": "src/App.tsx", "content": "export default function App() { return <div/> }"}</tool_call>'
            )
        },
    )
    recovered, truncated = graph_mod.recover_tool_calls(msg)
    assert truncated is False
    assert len(recovered.tool_calls) == 1
    assert recovered.tool_calls[0]["name"] == "write_file"
    assert recovered.tool_calls[0]["args"]["file_path"] == "src/App.tsx"


def test_recover_keeps_native_calls_and_adds_leaked_ones():
    msg = AIMessage(
        content='<tool_call>write_file\n{"file_path": "b.tsx", "content": "B"}</tool_call>',
        tool_calls=[{"name": "write_file", "args": {"file_path": "a.tsx", "content": "A"}, "id": "call_1", "type": "tool_call"}],
    )
    recovered, _ = graph_mod.recover_tool_calls(msg)
    assert [tc["args"]["file_path"] for tc in recovered.tool_calls] == ["a.tsx", "b.tsx"]
    assert "<tool_call>" not in recovered.content


def test_recover_markdown_code_block_fallback_to_write_file():
    msg = AIMessage(content="Here you go:\n```tsx\nimport React from 'react';\nexport default function App() { return <div/> }\n```\n")
    recovered, _ = graph_mod.recover_tool_calls(msg)
    assert recovered.tool_calls[0]["name"] == "write_file"
    assert recovered.tool_calls[0]["args"]["file_path"] == "src/App.tsx"


def test_recover_plain_text_untouched():
    msg = AIMessage(content="Just a normal answer, no tools needed.")
    recovered, truncated = graph_mod.recover_tool_calls(msg)
    assert recovered.tool_calls == []
    assert truncated is False
    assert recovered.content == "Just a normal answer, no tools needed."


# --- LiteLLMChatModel._convert_messages (history sanitization) ----------------

@pytest.fixture()
def model():
    return graph_mod.LiteLLMChatModel(model="openai/glm-5", api_key="test-key")


def test_convert_drops_orphan_tool_messages(model):
    msgs = [
        SystemMessage(content="sys"),
        HumanMessage(content="hi"),
        AIMessage(content="plain answer"),  # no tool_calls
        ToolMessage(content="orphan result", tool_call_id="call_x"),  # orphan
        HumanMessage(content="go on"),
    ]
    out = model._convert_messages(msgs)
    assert all(o["role"] != "tool" for o in out)


def test_convert_strips_leaked_xml_from_history(model):
    msgs = [
        HumanMessage(content="hi"),
        AIMessage(content='<tool_call>write_file\n{"file_path": "a.tsx", "content": "A"}</tool_call>'),
        ToolMessage(content="ok", tool_call_id="call_1"),
    ]
    out = model._convert_messages(msgs)
    assert "<tool_call>" not in json.dumps(out)


def test_convert_truncates_oversized_tool_output(model):
    msgs = [
        HumanMessage(content="hi"),
        AIMessage(content="reading", tool_calls=[{"name": "read_file", "args": {"file_path": "big.tsx"}, "id": "call_1", "type": "tool_call"}]),
        ToolMessage(content="x" * 20000, tool_call_id="call_1"),
    ]
    out = model._convert_messages(msgs)
    tool_msg = out[-1]
    assert tool_msg["role"] == "tool"
    assert len(tool_msg["content"]) < 8000
    assert "output truncated" in tool_msg["content"]


def test_convert_caps_history_length(model):
    msgs = [SystemMessage(content="sys")]
    for i in range(60):
        msgs.append(HumanMessage(content=f"q{i}"))
        msgs.append(AIMessage(content=f"a{i}"))
    out = model._convert_messages(msgs)
    assert len(out) <= 42
    assert out[0]["role"] == "system"
    # The last turn must survive the cap
    assert out[-1]["content"] == "a59"


def test_convert_drops_empty_assistant_turns(model):
    msgs = [
        HumanMessage(content="hi"),
        AIMessage(content=""),
        HumanMessage(content="still there?"),
    ]
    out = model._convert_messages(msgs)
    # Empty assistant turn dropped; the surrounding user turns merge into one
    assert len(out) == 1
    assert out[0]["role"] == "user"
    assert "hi" in out[0]["content"] and "still there?" in out[0]["content"]


# --- _StreamMask (SSE leak suppression) ---------------------------------------

def test_stream_mask_hides_complete_blocks():
    mask = _StreamMask()
    assert mask.feed('ok <tool_call>write_file\\n{"f": 1}</tool_call> done') == "ok  done"
    assert mask.flush() == ""


def test_stream_mask_handles_split_markers():
    mask = _StreamMask()
    out = mask.feed("hello <tool")
    out += mask.feed("_call>write_file\\n{}</tool")
    out += mask.feed("_call>world")
    assert out == "hello world"
    assert mask.flush() == ""


def test_stream_mask_think_blocks():
    mask = _StreamMask()
    out = mask.feed("a <think>secret plan</think> b")
    assert out == "a  b"


def test_stream_mask_flush_releases_pending_partial():
    mask = _StreamMask()
    out = mask.feed("text ending with <too")
    assert out == "text ending with "
    assert mask.flush() == "<too"


# --- end-to-end: empty-response guard nudges a "frozen" model -----------------

def test_empty_response_guard_retries_with_nudge(tmp_path, monkeypatch):
    """GLM freezes: first call returns thinking-only, no tool call. The nudge
    must produce a second, actionable call instead of a silent end."""
    monkeypatch.setattr(graph_mod.settings, "OPENAI_API_KEY", "test", raising=False)

    class FrozenThenWorkingModel:
        def __init__(self):
            self.calls = 0
            self.bound = False

        def bind_tools(self, tools, **kwargs):
            self.bound = True
            return self

        async def ainvoke(self, messages, **kwargs):
            self.calls += 1
            if self.calls == 1:
                # The freeze: reasoning only, no tool call, no visible text
                return AIMessage(content="", additional_kwargs={"reasoning_content": "hmm, planning..."})
            if self.calls == 2:
                # The nudge worked: an actionable tool call
                return AIMessage(
                    content="",
                    tool_calls=[{
                        "name": "write_file",
                        "args": {"file_path": "src/App.tsx", "content": "export default function App() { return <div>ok</div> }"},
                        "id": "call_test",
                        "type": "tool_call",
                    }],
                )
            # After the tool result: a plain final summary
            return AIMessage(content="App created successfully.")

    stub = FrozenThenWorkingModel()
    monkeypatch.setattr(graph_mod, "get_chat_model", lambda *a, **k: stub)
    g = graph_mod.build_graph(str(tmp_path), api_key="test", model="glm-5", base_url=None)

    async def run():
        return await g.ainvoke({
            "messages": [HumanMessage(content="build me an app")],
            "workspace_path": str(tmp_path),
        })

    result = asyncio.run(run())
    assert stub.calls >= 2, "nudge retry should issue a second model call"
    assert (tmp_path / "src" / "App.tsx").exists()


# --- end-to-end: fallback graph still runs and writes files -------------------

def test_fallback_graph_end_to_end(tmp_path, monkeypatch):
    monkeypatch.setattr(graph_mod.settings, "OPENAI_API_KEY", "", raising=False)
    g = graph_mod.build_graph(str(tmp_path), api_key=None, model=None, base_url=None)

    async def run():
        return await g.ainvoke({
            "messages": [HumanMessage(content="create a todo app")],
            "workspace_path": str(tmp_path),
        })

    result = asyncio.run(run())
    assert (tmp_path / "src" / "App.tsx").exists()
    written = (tmp_path / "src" / "App.tsx").read_text(encoding="utf-8")
    assert "export default function App" in written
    # The final assistant message is a visible summary, not silence
    final = result["messages"][-1]
    assert getattr(final, "content", "").strip()
