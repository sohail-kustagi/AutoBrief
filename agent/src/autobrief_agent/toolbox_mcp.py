"""Async Streamable HTTP MCP client for Microsoft Foundry Toolboxes."""

from __future__ import annotations

import base64
import json
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx2
from azure.identity.aio import DefaultAzureCredential
from mcp import ClientSession, MCPError
from mcp.client.streamable_http import streamable_http_client

DEFAULT_TOOLBOX_MCP_URL = (
    "https://foundry-autobrief-sk.services.ai.azure.com/api/projects/autobrief-proj"
    "/toolboxes/autobrief-browser/mcp?api-version=v1"
)
FOUNDRY_TOKEN_SCOPE = "https://ai.azure.com/.default"


@dataclass
class MCPToolCallRecord:
    """Structured telemetry record for a single MCP tool invocation."""

    tool_name: str
    arguments: dict[str, Any]
    latency_ms: float
    is_error: bool
    output_preview: str
    live_view_url: str | None = None
    recording_url: str | None = None


@dataclass
class MCPToolSpec:
    """Normalized MCP tool metadata ready to convert to OpenAI function definitions."""

    name: str
    description: str
    input_schema: dict[str, Any] = field(default_factory=dict)

    def to_openai_tool(self) -> dict[str, Any]:
        """Convert this MCP tool definition into an OpenAI-compatible function tool schema."""
        params = self.input_schema or {"type": "object", "properties": {}}
        if "type" not in params:
            params = {"type": "object", **params}
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description[:1024],
                "parameters": params,
            },
        }


def scrub_session_urls(text: str) -> tuple[str, str | None, str | None]:
    """Strip liveViewUrl and recordingUrl from create_browser_session JSON cleanly."""
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        return text, None, None
    if not isinstance(parsed, dict) or "browserSessionId" not in parsed:
        return text, None, None
    live_view_url = parsed.pop("liveViewUrl", None)
    recording_url = parsed.pop("recordingUrl", None)
    resolved_live = live_view_url if isinstance(live_view_url, str) and live_view_url else None
    resolved_rec = recording_url if isinstance(recording_url, str) and recording_url else None
    if not resolved_live and not resolved_rec:
        return text, None, None
    return json.dumps(parsed, ensure_ascii=False), resolved_live, resolved_rec


def scrub_live_view_url(text: str) -> tuple[str, str | None]:
    """Strip liveViewUrl from create_browser_session JSON so signed URLs are preserved cleanly."""
    cleaned, live_view_url, _ = scrub_session_urls(text)
    return cleaned, live_view_url


class FoundryToolboxMCPClient:
    """Client connecting to a published Foundry Toolbox MCP endpoint using Entra ID RBAC."""

    def __init__(
        self,
        toolbox_url: str = DEFAULT_TOOLBOX_MCP_URL,
        allowed_tools: set[str] | None = None,
        timeout_seconds: float = 120.0,
        extra_headers: dict[str, str] | None = None,
        screenshot_dir: str | Path | None = None,
    ) -> None:
        self.toolbox_url = toolbox_url
        self.allowed_tools = allowed_tools
        self.timeout_seconds = timeout_seconds
        self.extra_headers = dict(extra_headers) if extra_headers else {}
        self.screenshot_dir = Path(screenshot_dir) if screenshot_dir else None

    async def _get_bearer_token(self) -> str:
        async with DefaultAzureCredential() as credential:
            token = await credential.get_token(FOUNDRY_TOKEN_SCOPE)
            return token.token

    @asynccontextmanager
    async def connect(self) -> AsyncIterator["ToolboxSession"]:
        """Open an authenticated Streamable HTTP MCP session against the Foundry Toolbox."""
        token = await self._get_bearer_token()
        headers = {k: v for k, v in self.extra_headers.items() if k.lower() != "authorization"}
        headers["Authorization"] = f"Bearer {token}"
        async with httpx2.AsyncClient(
            headers=headers,
            timeout=httpx2.Timeout(self.timeout_seconds),
        ) as http_client:
            async with streamable_http_client(
                self.toolbox_url, http_client=http_client
            ) as (read_stream, write_stream):
                async with ClientSession(read_stream, write_stream) as session:
                    init_result = await session.initialize()
                    yield ToolboxSession(
                        session=session,
                        server_info=init_result.server_info,
                        allowed_tools=self.allowed_tools,
                        screenshot_dir=self.screenshot_dir,
                    )


class ToolboxSession:
    """Active MCP session with allowlist enforcement and per-call telemetry."""

    def __init__(
        self,
        session: Any,
        server_info: Any = None,
        allowed_tools: set[str] | None = None,
        screenshot_dir: str | Path | None = None,
    ) -> None:
        self._session = session
        self.server_info = server_info
        self.allowed_tools = allowed_tools
        self.screenshot_dir = Path(screenshot_dir) if screenshot_dir else None
        self._shot_counter = 0

    async def list_tools(self) -> list[MCPToolSpec]:
        """Discover tools from the Toolbox MCP server, filtered by allowed_tools if set."""
        res = await self._session.list_tools()
        specs: list[MCPToolSpec] = []
        for tool in res.tools:
            if self.allowed_tools is not None and tool.name not in self.allowed_tools:
                continue
            schema = getattr(tool, "input_schema", None) or getattr(tool, "inputSchema", None) or {}
            specs.append(
                MCPToolSpec(
                    name=tool.name,
                    description=tool.description or "",
                    input_schema=schema,
                )
            )
        return specs

    async def call_tool(
        self, name: str, arguments: dict[str, Any] | None = None
    ) -> tuple[str, MCPToolCallRecord]:
        """Invoke a Toolbox MCP tool while enforcing allowlists and timing the call."""
        args = arguments or {}
        if self.allowed_tools is not None and name not in self.allowed_tools:
            err_msg = f"Tool '{name}' is blocked by the client allowlist."
            record = MCPToolCallRecord(
                tool_name=name,
                arguments=args,
                latency_ms=0.0,
                is_error=True,
                output_preview=err_msg,
            )
            return json.dumps({"error": err_msg}), record

        start = time.perf_counter()
        try:
            result = await self._session.call_tool(name, args)
        except MCPError as exc:
            latency_ms = round((time.perf_counter() - start) * 1000, 2)
            err_payload = json.dumps({"error": str(exc), "code": exc.code})
            record = MCPToolCallRecord(
                tool_name=name,
                arguments=args,
                latency_ms=latency_ms,
                is_error=True,
                output_preview=err_payload[:300],
            )
            return err_payload, record

        latency_ms = round((time.perf_counter() - start) * 1000, 2)
        parts: list[str] = []
        live_view_url: str | None = None
        recording_url: str | None = None
        for block in getattr(result, "content", []) or []:
            text = getattr(block, "text", None)
            if text:
                cleaned, found_url, found_rec = scrub_session_urls(text)
                if found_url:
                    live_view_url = found_url
                if found_rec:
                    recording_url = found_rec
                parts.append(cleaned)
            elif getattr(block, "type", None) == "image":
                mime = getattr(block, "mime_type", getattr(block, "mimeType", "image/png"))
                img_data = getattr(block, "data", None)
                if self.screenshot_dir and isinstance(img_data, str) and img_data:
                    self._shot_counter += 1
                    ext = "jpg" if "jpeg" in mime or "jpg" in mime else "png"
                    self.screenshot_dir.mkdir(parents=True, exist_ok=True)
                    shot_path = self.screenshot_dir / f"shot_{self._shot_counter}.{ext}"
                    shot_path.write_bytes(base64.b64decode(img_data))
                    parts.append(f"[image:{mime} saved={shot_path}]")
                else:
                    parts.append(f"[image:{mime}]")

        combined = "\n".join(parts) if parts else json.dumps({"status": "ok"})
        is_error = bool(getattr(result, "is_error", getattr(result, "isError", False)))
        record = MCPToolCallRecord(
            tool_name=name,
            arguments=args,
            latency_ms=latency_ms,
            is_error=is_error,
            output_preview=combined[:400],
            live_view_url=live_view_url,
            recording_url=recording_url,
        )
        return combined, record
