"""Phase 1 unit tests for playbook loading, schemas, and DeepInfra client configuration."""

import json
from pathlib import Path
from types import SimpleNamespace

import httpx

from autobrief_agent.config import AgentSettings
from autobrief_agent.deepinfra_client import DeepInfraClient
from autobrief_agent.models import (
    ExtractedItem,
    ExtractionPayload,
    Playbook,
    load_playbook,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
PLAYBOOKS_DIR = REPO_ROOT / "playbooks"


def test_load_sample_playbooks() -> None:
    """Both starter playbooks in playbooks/ should validate cleanly against Playbook."""
    markets = load_playbook(PLAYBOOKS_DIR / "markets_futures.json")
    assert isinstance(markets, Playbook)
    assert markets.id == "markets-futures-daily"
    assert markets.approval_required is False
    assert len(markets.targets) == 1

    portal_b = load_playbook(PLAYBOOKS_DIR / "portal_b_prefill.json")
    assert portal_b.id == "portal-b-supervised-prefill"
    assert portal_b.approval_required is True
    assert portal_b.targets[0].secret_ref == "kv://autobrief-kv/portal-b-service-credentials"


def test_extraction_payload_roundtrip() -> None:
    """ExtractionPayload should serialize to JSON and deserialize losslessly."""
    payload = ExtractionPayload(
        playbook_id="markets-futures-daily",
        run_id="run-2026-12-16-001",
        trace_id="trace-abc",
        items=[
            ExtractedItem(
                source_name="Yahoo Finance",
                source_url="https://finance.yahoo.com/markets/commodities/",
                data={"symbol": "GC=F", "price": "2650.40"},
                screenshot_blob_url="https://autobrief.blob.core.windows.net/proofs/gc.png",
            )
        ],
    )
    serialized = payload.model_dump_json()
    restored = ExtractionPayload.model_validate_json(serialized)
    assert restored.playbook_id == payload.playbook_id
    assert restored.items[0].data["symbol"] == "GC=F"


def test_deepinfra_client_uses_configured_base_url() -> None:
    """DeepInfraClient should target the configured OpenAI-compatible base URL."""
    captured_requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured_requests.append(request)
        body = {
            "id": "chatcmpl-test",
            "object": "chat.completion",
            "created": 1700000000,
            "model": "meta-llama/Meta-Llama-3.1-70B-Instruct",
            "choices": [
                {
                    "index": 0,
                    "message": {"role": "assistant", "content": "OK"},
                    "finish_reason": "stop",
                }
            ],
        }
        return httpx.Response(status_code=200, json=body)

    from openai import OpenAI

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    settings = AgentSettings(
        deepinfra_api_key="test-key",
        deepinfra_base_url="https://api.deepinfra.com/v1/openai",
        deepinfra_model="meta-llama/Meta-Llama-3.1-70B-Instruct",
    )
    sdk_client = OpenAI(
        api_key=settings.deepinfra_api_key,
        base_url=settings.deepinfra_base_url,
        http_client=http_client,
    )
    client = DeepInfraClient(settings=settings, sync_client=sdk_client)
    result = client.health_check()

    assert result["status"] == "ok"
    assert result["reply"] == "OK"
    assert len(captured_requests) == 1
    assert str(captured_requests[0].url) == "https://api.deepinfra.com/v1/openai/chat/completions"
    assert captured_requests[0].headers["authorization"] == "Bearer test-key"
    parsed_body = json.loads(captured_requests[0].content.decode("utf-8"))
    assert parsed_body["model"] == "meta-llama/Meta-Llama-3.1-70B-Instruct"


def test_agent_settings_from_env(monkeypatch) -> None:
    """AgentSettings.from_env reads env vars without requiring any .env file."""
    monkeypatch.setenv("DEEPINFRA_API_KEY", "env-secret")
    monkeypatch.setenv("DEEPINFRA_MODEL", "Qwen/Qwen2.5-72B-Instruct")
    settings = AgentSettings.from_env()
    assert settings.deepinfra_api_key == "env-secret"
    assert settings.deepinfra_model == "Qwen/Qwen2.5-72B-Instruct"
    assert settings.deepinfra_base_url == "https://api.deepinfra.com/v1/openai"
