"""Microsoft Foundry Hosted Agent bridging DeepInfra LLM inference with Foundry Toolbox BAT."""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import time
from typing import Any

import httpx2
from azure.ai.agentserver.responses import (
    CreateResponse,
    ResponseContext,
    ResponseEventStream,
    ResponsesAgentServerHost,
)
from azure.identity import DefaultAzureCredential as SyncDefaultAzureCredential
from azure.identity.aio import DefaultAzureCredential as AsyncDefaultAzureCredential
from azure.keyvault.secrets import SecretClient
from mcp import ClientSession, MCPError
from mcp.client.streamable_http import streamable_http_client
from openai import AsyncOpenAI

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("autobrief-hosted-agent")

DEFAULT_TOOLBOX_ENDPOINT = (
    "https://foundry-autobrief-sk.services.ai.azure.com/api/projects/autobrief-proj"
    "/toolboxes/autobrief-browser/mcp?api-version=v1"
)
DEFAULT_KEY_VAULT_URI = "https://kv-autobrief-sk84.vault.azure.net/"
DEFAULT_DEEPINFRA_BASE_URL = "https://api.deepinfra.com/v1/openai"
DEFAULT_DEEPINFRA_MODEL = "meta-llama/Llama-3.3-70B-Instruct-Turbo"
FOUNDRY_TOKEN_SCOPE = "https://ai.azure.com/.default"

BLOCKED_TOOL_SUFFIXES = ("browser_run_code", "browser_evaluate")
MAX_TOOL_OUTPUT_CHARS = 24000

SYSTEM_PROMPT = """You are AutoBrief Hosted BAT Agent running on Microsoft Foundry, executing browser automation via Foundry Toolbox (BAT).

Rules:
1. Start by calling create_browser_session once and reuse the returned browserSessionId across all subsequent browser tool calls.
2. Always call browser_snapshot after browser_navigate before interacting with a new page. Pass the bare snapshot ref token (e.g. "e11", NOT "ref=e11") as target.
3. On large pages, use browser_find or scoped browser_snapshot(target=..., depth=...) to locate exact refs; never invent or guess element refs or selectors.
4. On any tool error or ToolTimeout, recover systematically: check for blocking dialogs with browser_handle_dialog, take a fresh browser_snapshot or run browser_find, and retry with a verified ref.
5. Close the browser session via close_browser_session when finished.
6. Never invent prices, dates, URLs, or facts not directly observed in tool outputs.
7. Return your final answer as clean JSON matching the user's requested fields, plus a brief status note.
"""

SECRET_REDACT_PATTERNS = [
    re.compile(r"(Bearer\s+)[A-Za-z0-9\-._~+/]+=*", re.IGNORECASE),
    re.compile(r"(https://(?:live\.playwright\.microsoft\.com|portal\.azure\.com)/#)[^\s\"'}]+"),
]


def redact_sensitive(value: str) -> str:
    """Redact bearer tokens and signed Live View / recording URL fragments."""
    out = value
    out = SECRET_REDACT_PATTERNS[0].sub(r"\1[REDACTED]", out)
    out = SECRET_REDACT_PATTERNS[1].sub(r"\1[REDACTED_SIGNED_TOKEN]", out)
    return out


def scrub_session_urls(text: str) -> tuple[str, str | None, str | None]:
    """Strip liveViewUrl and recordingUrl from create_browser_session JSON cleanly."""
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        return text, None, None
    if not isinstance(parsed, dict) or "browserSessionId" not in parsed:
        return text, None, None
    live_url = parsed.pop("liveViewUrl", None)
    rec_url = parsed.pop("recordingUrl", None)
    resolved_live = live_url if isinstance(live_url, str) and live_url else None
    resolved_rec = rec_url if isinstance(rec_url, str) and rec_url else None
    if not resolved_live and not resolved_rec:
        return text, None, None
    return json.dumps(parsed, ensure_ascii=False), resolved_live, resolved_rec


def truncate_tool_output(text: str, max_chars: int = MAX_TOOL_OUTPUT_CHARS) -> str:
    """Truncate long tool output keeping both head (70%) and tail (30%)."""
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


def _is_tool_allowed(name: str) -> bool:
    return not any(name.endswith(suffix) for suffix in BLOCKED_TOOL_SUFFIXES)


def _fetch_secret_sync(vault_uri: str, secret_name: str) -> str:
    credential = SyncDefaultAzureCredential()
    client = SecretClient(vault_url=vault_uri, credential=credential)
    secret = client.get_secret(secret_name)
    if not secret.value:
        raise ValueError(f"Secret '{secret_name}' in '{vault_uri}' is empty.")
    return secret.value


async def get_deepinfra_api_key(vault_uri: str) -> str:
    """Resolve DeepInfra API key from env or Azure Key Vault via Managed Identity / Entra ID."""
    env_key = os.environ.get("DEEPINFRA_API_KEY", "").strip()
    if env_key:
        return env_key
    return await asyncio.to_thread(_fetch_secret_sync, vault_uri, "deepinfra-api-key")


async def run_bat_workflow(task: str, call_id: str | None = None) -> dict[str, Any]:
    """Execute one end-to-end BAT browser workflow via Foundry Toolbox MCP."""
    run_start = time.perf_counter()
    toolbox_endpoint = os.environ.get("TOOLBOX_ENDPOINT", DEFAULT_TOOLBOX_ENDPOINT).strip()
    vault_uri = os.environ.get("KEY_VAULT_URI", DEFAULT_KEY_VAULT_URI).strip()
    base_url = os.environ.get("DEEPINFRA_BASE_URL", DEFAULT_DEEPINFRA_BASE_URL).strip()
    model = os.environ.get("DEEPINFRA_MODEL", DEFAULT_DEEPINFRA_MODEL).strip()
    max_steps = int(os.environ.get("MAX_STEPS", "16"))

    stage = "resolve_deepinfra_key"
    try:
        api_key = await get_deepinfra_api_key(vault_uri)

        stage = "acquire_foundry_token"
        async with AsyncDefaultAzureCredential() as cred:
            token = (await cred.get_token(FOUNDRY_TOKEN_SCOPE)).token

        headers: dict[str, str] = {"Authorization": f"Bearer {token}"}
        if call_id:
            headers["x-agent-foundry-call-id"] = call_id

        stage = "connect_toolbox_mcp"
        async with httpx2.AsyncClient(
            headers=headers,
            timeout=httpx2.Timeout(120.0),
        ) as http_client:
            async with streamable_http_client(
                toolbox_endpoint, http_client=http_client
            ) as (read_stream, write_stream):
                async with ClientSession(read_stream, write_stream) as mcp_session:
                    await mcp_session.initialize()
                    tools_res = await mcp_session.list_tools()

                    openai_tools: list[dict[str, Any]] = []
                    allowed_names: set[str] = set()
                    for tool in tools_res.tools:
                        if not _is_tool_allowed(tool.name):
                            continue
                        allowed_names.add(tool.name)
                        schema = (
                            getattr(tool, "input_schema", None)
                            or getattr(tool, "inputSchema", None)
                            or {"type": "object", "properties": {}}
                        )
                        if "type" not in schema:
                            schema = {"type": "object", **schema}
                        openai_tools.append(
                            {
                                "type": "function",
                                "function": {
                                    "name": tool.name,
                                    "description": (tool.description or "")[:1024],
                                    "parameters": schema,
                                },
                            }
                        )

                    openai_client = AsyncOpenAI(
                        api_key=api_key,
                        base_url=base_url,
                        timeout=90.0,
                    )
                    messages: list[dict[str, Any]] = [
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": task},
                    ]

                    browser_session_id: str | None = None
                    closed_by_agent = False
                    error_count = 0
                    llm_calls = 0
                    tool_calls_count = 0
                    total_llm_ms = 0.0
                    total_mcp_ms = 0.0
                    tool_trace: list[dict[str, Any]] = []
                    final_output = ""
                    status = "max_steps_reached"

                    stage = "agent_loop"
                    try:
                        for _ in range(max_steps):
                            t_llm = time.perf_counter()
                            resp = await openai_client.chat.completions.create(
                                model=model,
                                messages=messages,
                                tools=openai_tools,
                                tool_choice="auto",
                                temperature=0.1,
                            )
                            total_llm_ms += (time.perf_counter() - t_llm) * 1000
                            llm_calls += 1

                            msg = resp.choices[0].message
                            tool_calls = getattr(msg, "tool_calls", None) or []
                            if not tool_calls:
                                final_output = (msg.content or "").strip()
                                status = "completed"
                                break

                            messages.append(
                                {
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
                            )

                            for tc in tool_calls:
                                fn_name = tc.function.name
                                try:
                                    args = json.loads(tc.function.arguments or "{}")
                                except json.JSONDecodeError:
                                    args = {}

                                tool_calls_count += 1
                                if fn_name not in allowed_names:
                                    error_count += 1
                                    out_text = json.dumps(
                                        {"error": f"Tool '{fn_name}' is blocked by allowlist."}
                                    )
                                    tool_trace.append(
                                        {"tool": fn_name, "latency_ms": 0.0, "is_error": True}
                                    )
                                else:
                                    t_mcp = time.perf_counter()
                                    try:
                                        call_res = await mcp_session.call_tool(fn_name, args)
                                        lat_ms = round((time.perf_counter() - t_mcp) * 1000, 2)
                                        total_mcp_ms += lat_ms
                                        parts: list[str] = []
                                        for block in getattr(call_res, "content", []) or []:
                                            txt = getattr(block, "text", None)
                                            if txt:
                                                cleaned, _, _ = scrub_session_urls(txt)
                                                parts.append(cleaned)
                                            elif getattr(block, "type", None) == "image":
                                                mime = getattr(
                                                    block,
                                                    "mime_type",
                                                    getattr(block, "mimeType", "image/png"),
                                                )
                                                parts.append(f"[image:{mime}]")
                                        out_text = "\n".join(parts) if parts else '{"status":"ok"}'
                                        is_err = bool(
                                            getattr(
                                                call_res,
                                                "is_error",
                                                getattr(call_res, "isError", False),
                                            )
                                        )
                                    except MCPError as exc:
                                        lat_ms = round((time.perf_counter() - t_mcp) * 1000, 2)
                                        total_mcp_ms += lat_ms
                                        out_text = json.dumps(
                                            {"error": str(exc), "code": exc.code}
                                        )
                                        is_err = True

                                    if is_err:
                                        error_count += 1
                                    if fn_name.endswith("create_browser_session") and not is_err:
                                        try:
                                            parsed = json.loads(out_text)
                                            if isinstance(parsed, dict) and parsed.get("browserSessionId"):
                                                browser_session_id = str(parsed["browserSessionId"])
                                        except json.JSONDecodeError:
                                            pass
                                    if fn_name.endswith("close_browser_session") and not is_err:
                                        closed_by_agent = True

                                    tool_trace.append(
                                        {"tool": fn_name, "latency_ms": lat_ms, "is_error": is_err}
                                    )

                                messages.append(
                                    {
                                        "role": "tool",
                                        "tool_call_id": tc.id,
                                        "content": truncate_tool_output(out_text),
                                    }
                                )
                    finally:
                        if browser_session_id and not closed_by_agent:
                            close_name = next(
                                (n for n in allowed_names if n.endswith("close_browser_session")),
                                None,
                            )
                            if close_name:
                                try:
                                    await mcp_session.call_tool(
                                        close_name, {"browserSessionId": browser_session_id}
                                    )
                                except Exception as close_exc:
                                    logger.warning("Failed to close browser session: %s", close_exc)

                    return {
                        "hosted_env": "foundry-hosted",
                        "model": model,
                        "toolbox_endpoint": toolbox_endpoint,
                        "status": status,
                        "browser_session_id": browser_session_id,
                        "tool_calls_count": tool_calls_count,
                        "llm_calls": llm_calls,
                        "error_count": error_count,
                        "total_duration_ms": round((time.perf_counter() - run_start) * 1000, 2),
                        "total_mcp_latency_ms": round(total_mcp_ms, 2),
                        "total_llm_latency_ms": round(total_llm_ms, 2),
                        "tool_trace": tool_trace,
                        "result": redact_sensitive(final_output),
                    }
    except Exception as exc:
        logger.exception("Hosted agent BAT run failed at stage=%s", stage)
        return {
            "hosted_env": "foundry-hosted",
            "model": model,
            "toolbox_endpoint": toolbox_endpoint,
            "status": "error",
            "stage": stage,
            "error": redact_sensitive(f"{type(exc).__name__}: {exc}"),
            "total_duration_ms": round((time.perf_counter() - run_start) * 1000, 2),
        }


app = ResponsesAgentServerHost()


@app.response_handler
async def handle_create(
    request: CreateResponse,
    context: ResponseContext,
    cancellation_signal: asyncio.Event,
):
    """Handle Foundry Responses protocol v2.0.0 requests by running BAT via Foundry Toolbox."""
    stream = ResponseEventStream(
        response_id=context.response_id,
        request=request,
    )
    yield stream.emit_created()
    yield stream.emit_in_progress()

    user_input = (await context.get_input_text() or "").strip()
    if not user_input:
        user_input = "Open https://example.com, extract the page title, close the session, and return JSON."

    call_id = (
        getattr(context, "call_id", None)
        or os.environ.get("FOUNDRY_CALL_ID")
        or None
    )

    message_item = stream.add_output_item_message()
    yield message_item.emit_added()
    text_content = message_item.add_text_content()
    yield text_content.emit_added()

    if cancellation_signal.is_set():
        yield stream.emit_incomplete("cancelled")
        return

    payload = await run_bat_workflow(user_input, call_id=call_id)
    out_json = json.dumps(payload, indent=2, ensure_ascii=False)
    yield text_content.emit_delta(out_json)

    yield text_content.emit_text_done()
    yield text_content.emit_done()
    yield message_item.emit_done()
    yield stream.emit_completed()


if __name__ == "__main__":
    app.run()
