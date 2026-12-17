"""CLI runner to execute a live BAT workflow via Foundry Toolbox and save sanitized telemetry."""

from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path

from autobrief_agent.bat_runner import BATAgentRunner
from autobrief_agent.config import AgentSettings
from autobrief_agent.models import load_playbook
from autobrief_agent.secrets import get_deepinfra_api_key
from autobrief_agent.toolbox_mcp import DEFAULT_TOOLBOX_MCP_URL, FoundryToolboxMCPClient


async def _run(args: argparse.Namespace) -> int:
    task_text = args.task
    if args.playbook:
        pb = load_playbook(Path(args.playbook))
        targets_desc = "; ".join(
            f"{t.name} ({t.url}, filters={json.dumps(t.filters)})" for t in pb.targets
        )
        task_text = (
            f"Execute playbook '{pb.name}' ({pb.id}). "
            f"Targets: {targets_desc}. "
            f"Extract fields {pb.extraction_schema.fields} as JSON."
        )

    if not task_text:
        raise SystemExit("Provide either --task or --playbook.")

    settings = AgentSettings.from_env()
    settings.deepinfra_api_key = get_deepinfra_api_key()
    if args.model:
        settings.deepinfra_model = args.model

    allowed = set(args.allow_tools.split(",")) if args.allow_tools else None
    mcp_client = FoundryToolboxMCPClient(
        toolbox_url=args.toolbox_url,
        allowed_tools=allowed,
    )
    runner = BATAgentRunner(settings=settings, max_steps=args.max_steps)

    async with mcp_client.connect() as session:
        result = await runner.run_task(
            session=session,
            task=task_text,
            toolbox_url=args.toolbox_url,
            keep_session_open=args.keep_open,
        )

    print(result.model_dump_json(indent=2))
    if args.out:
        sanitized = result.model_copy()
        if sanitized.live_view_url and "#" in sanitized.live_view_url:
            sanitized.live_view_url = (
                sanitized.live_view_url.split("#", 1)[0] + "#[REDACTED_SIGNED_TOKEN]"
            )
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(sanitized.model_dump_json(indent=2) + "\n", encoding="utf-8")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Run AutoBrief BAT workflow via Foundry Toolbox.")
    parser.add_argument("--task", help="Natural-language browser task.")
    parser.add_argument("--playbook", help="Path to a JSON playbook.")
    parser.add_argument("--toolbox-url", default=DEFAULT_TOOLBOX_MCP_URL)
    parser.add_argument("--model", default="meta-llama/Llama-3.3-70B-Instruct-Turbo")
    parser.add_argument("--max-steps", type=int, default=12)
    parser.add_argument("--allow-tools", default="")
    parser.add_argument("--keep-open", action="store_true")
    parser.add_argument("--out", help="Optional path to write JSON run trace.")
    args = parser.parse_args()
    return asyncio.run(_run(args))


if __name__ == "__main__":
    raise SystemExit(main())
