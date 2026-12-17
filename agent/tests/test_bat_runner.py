"""Unit tests for BAT-via-Toolbox MCP client, allowlists, scrubbing, and agent loop."""

import asyncio
import json
from types import SimpleNamespace

from autobrief_agent.bat_runner import BATAgentRunner, redact_text
from autobrief_agent.config import AgentSettings
from autobrief_agent.toolbox_mcp import MCPToolSpec, ToolboxSession, scrub_live_view_url


class FakeMCPSession:
    """In-memory mock MCP session returning deterministic tool responses."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict]] = []

    async def list_tools(self):
        return SimpleNamespace(
            tools=[
                SimpleNamespace(
                    name="pw-autobrief-conn___create_browser_session",
                    description="Create session",
                    input_schema={"type": "object", "properties": {}},
                ),
                SimpleNamespace(
                    name="pw-autobrief-conn___browser_navigate",
                    description="Navigate",
                    input_schema={
                        "type": "object",
                        "properties": {
                            "browserSessionId": {"type": "string"},
                            "url": {"type": "string"},
                        },
                    },
                ),
                SimpleNamespace(
                    name="pw-autobrief-conn___browser_run_code",
                    description="Run arbitrary code",
                    input_schema={"type": "object", "properties": {}},
                ),
                SimpleNamespace(
                    name="pw-autobrief-conn___close_browser_session",
                    description="Close session",
                    input_schema={
                        "type": "object",
                        "properties": {"browserSessionId": {"type": "string"}},
                    },
                ),
            ]
        )

    async def call_tool(self, name: str, arguments: dict):
        self.calls.append((name, arguments))
        if name.endswith("create_browser_session"):
            payload = {
                "browserSessionId": "sess-123",
                "liveViewUrl": "https://eastus.api.playwright.microsoft.com/live#secret-frag",
            }
            return SimpleNamespace(
                content=[SimpleNamespace(type="text", text=json.dumps(payload))],
                is_error=False,
            )
        return SimpleNamespace(
            content=[SimpleNamespace(type="text", text='{"ok": true, "title": "Example"}')],
            is_error=False,
        )


def test_scrub_live_view_url_extracts_and_removes() -> None:
    raw = json.dumps({"browserSessionId": "s1", "liveViewUrl": "https://live.example/#tok"})
    cleaned, url = scrub_live_view_url(raw)
    assert url == "https://live.example/#tok"
    assert "liveViewUrl" not in cleaned
    assert json.loads(cleaned)["browserSessionId"] == "s1"


def test_toolbox_allowlist_filters_and_blocks() -> None:
    fake = FakeMCPSession()
    session = ToolboxSession(
        session=fake,
        allowed_tools={
            "pw-autobrief-conn___create_browser_session",
            "pw-autobrief-conn___browser_navigate",
            "pw-autobrief-conn___close_browser_session",
        },
    )
    tools = asyncio.run(session.list_tools())
    names = [t.name for t in tools]
    assert "pw-autobrief-conn___browser_run_code" not in names
    assert len(names) == 3

    out, rec = asyncio.run(session.call_tool("pw-autobrief-conn___browser_run_code", {}))
    assert rec.is_error is True
    assert "blocked" in out


def test_bat_runner_executes_mocked_multi_step_loop() -> None:
    fake_mcp = FakeMCPSession()
    session = ToolboxSession(session=fake_mcp)

    turn_responses = [
        SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(
                        content="",
                        tool_calls=[
                            SimpleNamespace(
                                id="call_1",
                                function=SimpleNamespace(
                                    name="pw-autobrief-conn___create_browser_session",
                                    arguments="{}",
                                ),
                            )
                        ],
                    )
                )
            ]
        ),
        SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(
                        content="",
                        tool_calls=[
                            SimpleNamespace(
                                id="call_2",
                                function=SimpleNamespace(
                                    name="pw-autobrief-conn___browser_navigate",
                                    arguments='{"browserSessionId": "sess-123", "url": "https://example.com"}',
                                ),
                            )
                        ],
                    )
                )
            ]
        ),
        SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(
                        content='{"title": "Example"}',
                        tool_calls=None,
                    )
                )
            ]
        ),
    ]

    class FakeCompletions:
        def __init__(self) -> None:
            self.idx = 0

        async def create(self, **kwargs):
            resp = turn_responses[self.idx]
            self.idx += 1
            return resp

    fake_openai = SimpleNamespace(chat=SimpleNamespace(completions=FakeCompletions()))
    settings = AgentSettings(deepinfra_api_key="dummy", deepinfra_model="test-model")
    runner = BATAgentRunner(settings=settings, async_openai=fake_openai, max_steps=6)

    result = asyncio.run(runner.run_task(session=session, task="Visit example.com"))
    assert result.status == "completed"
    assert result.browser_session_id == "sess-123"
    assert result.live_view_url == "https://eastus.api.playwright.microsoft.com/live#secret-frag"
    assert result.llm_calls == 3
    # Agent didn't close explicitly, so runner auto-closed the session
    assert [c[0] for c in fake_mcp.calls] == [
        "pw-autobrief-conn___create_browser_session",
        "pw-autobrief-conn___browser_navigate",
        "pw-autobrief-conn___close_browser_session",
    ]


def test_redact_text_strips_bearer_tokens() -> None:
    assert redact_text("Authorization: Bearer abc.123_xyz") == "Authorization: Bearer [REDACTED]"
