"""DeepInfra + Foundry Toolbox BAT agent runner for live browser workflows."""

from __future__ import annotations

import json
import re
import time
from collections.abc import Callable
from typing import Any

from openai import AsyncOpenAI
from pydantic import BaseModel, Field

from autobrief_agent.config import AgentSettings
from autobrief_agent.toolbox_mcp import MCPToolCallRecord, MCPToolSpec, ToolboxSession

SYSTEM_PROMPT = """You are AutoBrief BAT Explorer, a browser automation agent using Microsoft Foundry's Browser Automation Tool (BAT) via Foundry Toolbox.

Rules:
1. If an existing browserSessionId is already provided in the user message (for example after human Take Control intervention), do NOT call create_browser_session; immediately take a fresh browser_snapshot using that browserSessionId to inspect the current page state.
2. Otherwise, start by calling create_browser_session once and reuse the returned browserSessionId across all subsequent browser tool calls.
3. Always call browser_snapshot after browser_navigate before interacting with a new page. Pass the bare snapshot ref token (e.g. "e11", NOT "ref=e11") as target. On large pages, use browser_find or scoped browser_snapshot(target=..., depth=...) to locate exact refs; never invent or guess element refs or selectors.
4. On any tool error or ToolTimeout, recover systematically: check for blocking dialogs with browser_handle_dialog, take a fresh browser_snapshot or run browser_find, and retry with a verified ref rather than repeating the same failing call.
5. Close the browser session via close_browser_session when finished unless told to keep it open.
6. Never invent prices, dates, URLs, or facts not directly observed in tool outputs.
7. Return your final answer as clean JSON matching the user's requested fields, plus a brief status note.
"""


def truncate_tool_output(text: str, max_chars: int) -> str:
    """Truncate long tool output keeping both head (70%) and tail (30%) to preserve footer controls."""
    if max_chars <= 0 or len(text) <= max_chars:
        return text
    head_len = int(max_chars * 0.7)
    tail_len = max_chars - head_len
    marker = (
        f"\n...[truncated {len(text) - max_chars} chars of snapshot; "
        "use browser_find or scoped browser_snapshot(target=..., depth=...) for missing refs]...\n"
    )
    tail_part = text[-tail_len:] if tail_len > 0 else ""
    return text[:head_len] + marker + tail_part

SECRET_REDACT_PATTERNS = [
    re.compile(r"(Bearer\s+)[A-Za-z0-9\-._~+/]+=*", re.IGNORECASE),
]


def redact_text(value: str) -> str:
    """Redact bearer tokens before writing trace summaries to disk."""
    out = value
    for pattern in SECRET_REDACT_PATTERNS:
        out = pattern.sub(r"\1[REDACTED]", out)
    return out


class BATRunResult(BaseModel):
    """Structured execution report and telemetry for a BAT-via-Toolbox run."""

    task: str
    model: str
    toolbox_url: str
    status: str
    final_output: str
    browser_session_id: str | None = None
    live_view_url: str | None = None
    recording_url: str | None = None
    discovered_tools: list[str] = Field(default_factory=list)
    tool_calls: list[dict[str, Any]] = Field(default_factory=list)
    llm_calls: int = 0
    error_count: int = 0
    recovered_errors: int = 0
    resumed_session: bool = False
    total_llm_latency_ms: float = 0.0
    total_mcp_latency_ms: float = 0.0
    total_duration_ms: float = 0.0


class BATAgentRunner:
    """Runs multi-step browser tasks by bridging DeepInfra tool-calling with Foundry Toolbox MCP."""

    def __init__(
        self,
        settings: AgentSettings,
        async_openai: AsyncOpenAI | None = None,
        max_steps: int = 12,
        max_tool_output_chars: int = 24000,
    ) -> None:
        self.settings = settings
        self.max_steps = max_steps
        self.max_tool_output_chars = max_tool_output_chars
        self._client = async_openai

    def _get_client(self) -> AsyncOpenAI:
        if self._client is not None:
            return self._client
        if not self.settings.deepinfra_api_key:
            raise ValueError("DEEPINFRA_API_KEY must be resolved before running BATAgentRunner.")
        self._client = AsyncOpenAI(
            api_key=self.settings.deepinfra_api_key,
            base_url=self.settings.deepinfra_base_url,
            timeout=90.0,
        )
        return self._client

    async def run_task(
        self,
        session: ToolboxSession | Any,
        task: str,
        toolbox_url: str = "",
        keep_session_open: bool = False,
        existing_session_id: str | None = None,
        on_live_view_url: Callable[[str, str], None] | None = None,
        on_tool_call: Callable[[MCPToolCallRecord], None] | None = None,
    ) -> BATRunResult:
        """Execute a browser automation task against an active Toolbox MCP session."""
        run_start = time.perf_counter()
        tools: list[MCPToolSpec] = await session.list_tools()
        openai_tools = [t.to_openai_tool() for t in tools]

        resumed_session = bool(existing_session_id)
        user_content = task
        if existing_session_id:
            user_content = (
                f"Active browserSessionId: {existing_session_id}\n"
                "Do NOT call create_browser_session. Reuse this browserSessionId and immediately "
                "call browser_snapshot to observe the current page state.\n\n"
                f"Task:\n{task}"
            )

        messages: list[dict[str, Any]] = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_content},
        ]

        client = self._get_client()
        tool_records: list[MCPToolCallRecord] = []
        browser_session_id: str | None = existing_session_id
        live_view_url: str | None = None
        recording_url: str | None = None
        llm_calls = 0
        total_llm_ms = 0.0
        final_output = ""
        status = "max_steps_reached"
        closed_by_agent = False
        pending_errors = 0
        error_count = 0
        recovered_errors = 0

        for _ in range(self.max_steps):
            llm_start = time.perf_counter()
            response = await client.chat.completions.create(
                model=self.settings.deepinfra_model,
                messages=messages,
                tools=openai_tools,
                tool_choice="auto",
                temperature=0.1,
            )
            total_llm_ms += (time.perf_counter() - llm_start) * 1000
            llm_calls += 1

            msg = response.choices[0].message
            tool_calls = getattr(msg, "tool_calls", None) or []

            if not tool_calls:
                final_output = (msg.content or "").strip()
                status = "completed"
                break

            assistant_entry: dict[str, Any] = {
                "role": "assistant",
                "content": msg.content or "",
                "tool_calls": [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.function.name,
                            "arguments": tc.function.arguments,
                        },
                    }
                    for tc in tool_calls
                ],
            }
            messages.append(assistant_entry)

            for tc in tool_calls:
                fn_name = tc.function.name
                try:
                    args = json.loads(tc.function.arguments or "{}")
                except json.JSONDecodeError:
                    args = {}

                output_text, record = await session.call_tool(fn_name, args)
                tool_records.append(record)
                if on_tool_call:
                    on_tool_call(record)

                if record.is_error:
                    error_count += 1
                    pending_errors += 1
                elif pending_errors > 0:
                    recovered_errors += pending_errors
                    pending_errors = 0

                if record.live_view_url:
                    live_view_url = record.live_view_url
                if record.recording_url:
                    recording_url = record.recording_url
                if fn_name.endswith("create_browser_session") and not record.is_error:
                    try:
                        parsed = json.loads(output_text)
                        if isinstance(parsed, dict) and parsed.get("browserSessionId"):
                            browser_session_id = str(parsed["browserSessionId"])
                    except json.JSONDecodeError:
                        pass
                    if on_live_view_url and browser_session_id and live_view_url:
                        on_live_view_url(browser_session_id, live_view_url)
                if fn_name.endswith("close_browser_session") and not record.is_error:
                    closed_by_agent = True

                output_text = truncate_tool_output(output_text, self.max_tool_output_chars)

                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": output_text,
                    }
                )

        if status == "completed" and pending_errors > 0:
            recovered_errors += pending_errors
            pending_errors = 0

        if browser_session_id and not keep_session_open and not closed_by_agent:
            close_tool = next(
                (t.name for t in tools if t.name.endswith("close_browser_session")),
                None,
            )
            if close_tool:
                _, close_rec = await session.call_tool(
                    close_tool, {"browserSessionId": browser_session_id}
                )
                tool_records.append(close_rec)

        total_duration_ms = round((time.perf_counter() - run_start) * 1000, 2)
        total_mcp_ms = round(sum(r.latency_ms for r in tool_records), 2)

        return BATRunResult(
            task=task,
            model=self.settings.deepinfra_model,
            toolbox_url=toolbox_url,
            status=status,
            final_output=redact_text(final_output),
            browser_session_id=browser_session_id,
            live_view_url=live_view_url,
            recording_url=recording_url,
            discovered_tools=[t.name for t in tools],
            tool_calls=[
                {
                    "tool_name": r.tool_name,
                    "arguments": r.arguments,
                    "latency_ms": r.latency_ms,
                    "is_error": r.is_error,
                    "output_preview": redact_text(r.output_preview),
                }
                for r in tool_records
            ],
            llm_calls=llm_calls,
            error_count=error_count,
            recovered_errors=recovered_errors,
            resumed_session=resumed_session,
            total_llm_latency_ms=round(total_llm_ms, 2),
            total_mcp_latency_ms=total_mcp_ms,
            total_duration_ms=total_duration_ms,
        )
