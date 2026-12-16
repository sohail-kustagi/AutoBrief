"""OpenAI-compatible client wrapper targeting DeepInfra for AutoBrief reasoning."""

import time
from typing import Any

from openai import AsyncOpenAI, OpenAI

from autobrief_agent.config import AgentSettings


class DeepInfraClient:
    """Thin sync/async wrapper around OpenAI SDK pointed at DeepInfra."""

    def __init__(
        self,
        settings: AgentSettings | None = None,
        sync_client: OpenAI | None = None,
        async_client: AsyncOpenAI | None = None,
    ) -> None:
        self.settings = settings or AgentSettings.from_env()
        self._sync_client = sync_client
        self._async_client = async_client

    def _get_sync_client(self) -> OpenAI:
        if self._sync_client is not None:
            return self._sync_client
        if not self.settings.deepinfra_api_key:
            raise ValueError("DEEPINFRA_API_KEY is not set in environment.")
        self._sync_client = OpenAI(
            api_key=self.settings.deepinfra_api_key,
            base_url=self.settings.deepinfra_base_url,
        )
        return self._sync_client

    def _get_async_client(self) -> AsyncOpenAI:
        if self._async_client is not None:
            return self._async_client
        if not self.settings.deepinfra_api_key:
            raise ValueError("DEEPINFRA_API_KEY is not set in environment.")
        self._async_client = AsyncOpenAI(
            api_key=self.settings.deepinfra_api_key,
            base_url=self.settings.deepinfra_base_url,
        )
        return self._async_client

    def health_check(self) -> dict[str, Any]:
        """Run a minimal chat completion against DeepInfra and return latency/model metadata."""
        client = self._get_sync_client()
        start = time.perf_counter()
        response = client.chat.completions.create(
            model=self.settings.deepinfra_model,
            messages=[{"role": "user", "content": "Reply with exactly: OK"}],
            max_tokens=8,
            temperature=0,
        )
        latency_ms = round((time.perf_counter() - start) * 1000, 2)
        reply = response.choices[0].message.content if response.choices else ""
        return {
            "status": "ok",
            "base_url": self.settings.deepinfra_base_url,
            "model": response.model or self.settings.deepinfra_model,
            "reply": (reply or "").strip(),
            "latency_ms": latency_ms,
        }

    async def ahealth_check(self) -> dict[str, Any]:
        """Async variant of health_check for the Hosted Agent runtime."""
        client = self._get_async_client()
        start = time.perf_counter()
        response = await client.chat.completions.create(
            model=self.settings.deepinfra_model,
            messages=[{"role": "user", "content": "Reply with exactly: OK"}],
            max_tokens=8,
            temperature=0,
        )
        latency_ms = round((time.perf_counter() - start) * 1000, 2)
        reply = response.choices[0].message.content if response.choices else ""
        return {
            "status": "ok",
            "base_url": self.settings.deepinfra_base_url,
            "model": response.model or self.settings.deepinfra_model,
            "reply": (reply or "").strip(),
            "latency_ms": latency_ms,
        }
