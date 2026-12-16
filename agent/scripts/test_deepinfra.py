"""Day 1 CLI smoke test for DeepInfra OpenAI-compatible connectivity."""

import json
import sys

from autobrief_agent.config import AgentSettings
from autobrief_agent.deepinfra_client import DeepInfraClient


def main() -> int:
    settings = AgentSettings.from_env()
    if not settings.deepinfra_api_key:
        print(
            "SKIP: DEEPINFRA_API_KEY is not set in the environment. "
            "Export DEEPINFRA_API_KEY and re-run to verify live DeepInfra connectivity."
        )
        return 0

    client = DeepInfraClient(settings=settings)
    result = client.health_check()
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
