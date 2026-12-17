"""Async Streamable HTTP MCP client for Microsoft Foundry Toolboxes."""

from __future__ import annotations

import json
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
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


def scrub_live_view_url(text: str) -> tuple[str, str | None]:
    """Strip liveViewUrl from create_browser_session JSON so signed URLs are preserved cleanly."""
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        return text, None
    if not isinstance(parsed, dict) or "browserSessionId" not in parsed:
        return text, None
    live_view_url = parsed.pop("liveViewUrl", None)
    if not isinstance(live_view_url, str) or not live_view_url:
        return text, None
    return json.dumps(parsed, ensure_ascii=False), live_view_url


class FoundryToolboxMCPClient:
    """Client connecting to a published Foundry Toolbox MCP endpoint using Entra ID RBAC."""

    def __init__(
        self,
        toolbox_url: str = DEFAULT_TOOLBOX_MCP_URL,
        allowed_tools: set[str] | None = None,
        timeout_seconds: float = 120.0,
    ) -> None:
        self.toolbox_url = toolbox_url
        self.allowed_tools = allowed_tools
        self.timeout_seconds = timeout_seconds

    async def _get_bearer_token(self) -> str:
        async with DefaultAzureCredential() as credential:
            token = await credential.get_token(FOUNDRY_TOKEN_SCOPE)
            return token.token

    @asynccontextmanager
    async def connect(self) -> AsyncIterator["ToolboxSession"]:
        """Open an authenticated Streamable HTTP MCP session against the Foundry Toolbox."""
        token = await self._get_bearer_token()
        async with httpx2.AsyncClient(
            headers={"Authorization": f"Bearer {token}"},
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
                    )


class ToolboxSession:
    """Active MCP session with allowlist enforcement and per-call telemetry."""

    def __init__(
        self,
        session: Any,
        server_info: Any = None,
        allowed_tools: set[str] | None = None,
    ) -> None:
        self._session = session
        self.server_info = server_info
        self.allowed_tools = allowed_tools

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
        for block in getattr(result, "content", []) or []:
            text = getattr(block, "text", None)
            if text:
                cleaned, found_url = scrub_live_view_url(text)
                if found_url:
                    live_view_url = found_url
                parts.append(cleaned)
            elif getattr(block, "type", None) == "image":
                mime = getattr(block, "mime_type", getattr(block, "mimeType", "image/png"))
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
        )
        return combined, record
