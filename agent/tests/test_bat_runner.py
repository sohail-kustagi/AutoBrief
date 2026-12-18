"""Unit tests for BAT-via-Toolbox MCP client, allowlists, scrubbing, and agent loop."""

import asyncio
import json
from types import SimpleNamespace

from autobrief_agent.bat_runner import BATAgentRunner, redact_text, truncate_tool_output
from autobrief_agent.config import AgentSettings
from autobrief_agent.toolbox_mcp import (
    FoundryToolboxMCPClient,
    MCPToolSpec,
    ToolboxSession,
    scrub_live_view_url,
    scrub_session_urls,
)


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


def test_scrub_session_urls_extracts_live_and_recording() -> None:
    raw = json.dumps(
        {
            "browserSessionId": "s2",
            "liveViewUrl": "https://live.example/#tok",
            "recordingUrl": "https://rec.example/#rtok",
        }
    )
    cleaned, live, rec = scrub_session_urls(raw)
    assert live == "https://live.example/#tok"
    assert rec == "https://rec.example/#rtok"
    assert "liveViewUrl" not in cleaned
    assert "recordingUrl" not in cleaned
    assert json.loads(cleaned)["browserSessionId"] == "s2"


def test_truncate_tool_output_keeps_head_and_tail() -> None:
    text = "HEAD_" * 40 + "MIDDLE_" * 40 + "TAIL_" * 40
    truncated = truncate_tool_output(text, 100)
    assert truncated.startswith("HEAD_")
    assert truncated.endswith("TAIL_")
    assert "browser_find" in truncated


def test_bat_runner_resumes_existing_session_and_tracks_errors() -> None:
    class RecoveryFakeMCPSession(FakeMCPSession):
        async def call_tool(self, name: str, arguments: dict):
            self.calls.append((name, arguments))
            if len(self.calls) == 1:
                return SimpleNamespace(
                    content=[SimpleNamespace(type="text", text="ToolTimeout: element not found")],
                    is_error=True,
                )
            return SimpleNamespace(
                content=[SimpleNamespace(type="text", text='{"ok": true, "title": "Recovered"}')],
                is_error=False,
            )

    fake_mcp = RecoveryFakeMCPSession()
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
                                    name="pw-autobrief-conn___browser_navigate",
                                    arguments='{"browserSessionId": "sess-existing", "url": "https://example.com"}',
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
                                    arguments='{"browserSessionId": "sess-existing", "url": "https://example.com"}',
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
                        content='{"title": "Recovered"}',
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

    result = asyncio.run(
        runner.run_task(
            session=session,
            task="Resume and inspect",
            existing_session_id="sess-existing",
        )
    )
    assert result.resumed_session is True
    assert result.browser_session_id == "sess-existing"
    assert result.error_count == 1
    assert result.recovered_errors == 1
    assert not any(c[0].endswith("create_browser_session") for c in fake_mcp.calls)
    assert fake_mcp.calls[-1][0].endswith("close_browser_session")


def test_bat_runner_invokes_on_live_view_url_and_captures_recording() -> None:
    class RecFakeMCPSession(FakeMCPSession):
        async def call_tool(self, name: str, arguments: dict):
            self.calls.append((name, arguments))
            if name.endswith("create_browser_session"):
                payload = {
                    "browserSessionId": "sess-999",
                    "liveViewUrl": "https://live.example/#l999",
                    "recordingUrl": "https://rec.example/#r999",
                }
                return SimpleNamespace(
                    content=[SimpleNamespace(type="text", text=json.dumps(payload))],
                    is_error=False,
                )
            return SimpleNamespace(
                content=[SimpleNamespace(type="text", text='{"ok": true}')],
                is_error=False,
            )

    fake_mcp = RecFakeMCPSession()
    session = ToolboxSession(session=fake_mcp)
    turn_responses = [
        SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(
                        content="",
                        tool_calls=[
                            SimpleNamespace(
                                id="c1",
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
                    message=SimpleNamespace(content='{"done": true}', tool_calls=None)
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

    captured: list[tuple[str, str]] = []
    fake_openai = SimpleNamespace(chat=SimpleNamespace(completions=FakeCompletions()))
    settings = AgentSettings(deepinfra_api_key="dummy", deepinfra_model="test-model")
    runner = BATAgentRunner(settings=settings, async_openai=fake_openai, max_steps=4)

    result = asyncio.run(
        runner.run_task(
            session=session,
            task="Open session",
            on_live_view_url=lambda sid, url: captured.append((sid, url)),
        )
    )
    assert captured == [("sess-999", "https://live.example/#l999")]
    assert result.recording_url == "https://rec.example/#r999"


def test_toolbox_client_stores_extra_headers() -> None:
    client = FoundryToolboxMCPClient(
        extra_headers={"x-ms-enable-sessionartifacts": "Enabled"},
    )
    assert client.extra_headers == {"x-ms-enable-sessionartifacts": "Enabled"}
