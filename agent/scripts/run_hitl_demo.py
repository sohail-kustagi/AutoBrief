"""Interactive two-phase HITL runner: Live View, Take Control, and Agent Resumption."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

from autobrief_agent.bat_runner import BATAgentRunner, BATRunResult
from autobrief_agent.config import AgentSettings
from autobrief_agent.secrets import get_deepinfra_api_key
from autobrief_agent.toolbox_mcp import DEFAULT_TOOLBOX_MCP_URL, FoundryToolboxMCPClient

DEFAULT_PHASE2_TASK = (
    "The human operator has completed interactive steps via Take Control. "
    "Take a fresh browser_snapshot on the current browserSessionId, verify the resulting authenticated or updated page state, "
    "take a browser_take_screenshot as visual proof, close the browser session, and return a clean JSON summary."
)


def _redact_result(res: BATRunResult | dict) -> dict:
    data = res.model_dump() if isinstance(res, BATRunResult) else dict(res)
    for key in ("live_view_url", "recording_url"):
        val = data.get(key)
        if isinstance(val, str) and "#" in val:
            data[key] = val.split("#", 1)[0] + "#[REDACTED_SIGNED_TOKEN]"
    return data


async def _run_deterministic_phase1(session, url: str, toolbox_url: str) -> dict:
    """Open session, navigate directly to target URL, and snapshot without LLM delay."""
    t0 = time.perf_counter()
    tools = await session.list_tools()
    tool_names = [t.name for t in tools]

    def _find_tool(suffix: str) -> str:
        match = next((n for n in tool_names if n.endswith(suffix)), None)
        if not match:
            raise SystemExit(f"Required BAT tool '*{suffix}' not found in Toolbox.")
        return match

    records = []
    create_out, create_rec = await session.call_tool(_find_tool("create_browser_session"), {})
    records.append(create_rec)
    if create_rec.is_error:
        raise SystemExit(f"create_browser_session failed: {create_out}")

    sess_id = str(json.loads(create_out)["browserSessionId"])
    live_url = create_rec.live_view_url
    if live_url:
        print(f"\n[LIVE_VIEW_URL] {live_url}", flush=True)
    print(f"[SESSION_ID]    {sess_id}", flush=True)

    nav_out, nav_rec = await session.call_tool(
        _find_tool("browser_navigate"),
        {"browserSessionId": sess_id, "url": url},
    )
    records.append(nav_rec)
    nav_line = " | ".join(line.strip() for line in nav_out.splitlines()[:2])
    print(f"[PHASE1_NAV]    {nav_line}", flush=True)

    snap_out, snap_rec = await session.call_tool(
        _find_tool("browser_snapshot"),
        {"browserSessionId": sess_id, "depth": 6},
    )
    records.append(snap_rec)
    print(f"[PHASE1_SNAP]   chars={len(snap_out)} is_error={snap_rec.is_error}\n", flush=True)

    return {
        "mode": "deterministic",
        "toolbox_url": toolbox_url,
        "status": "paused_for_hitl" if not nav_rec.is_error else "nav_error",
        "browser_session_id": sess_id,
        "live_view_url": live_url,
        "recording_url": create_rec.recording_url,
        "nav_summary": nav_line,
        "snapshot_preview": snap_out[:1000],
        "tool_calls": [
            {
                "tool_name": r.tool_name,
                "arguments": r.arguments,
                "latency_ms": r.latency_ms,
                "is_error": r.is_error,
                "output_preview": r.output_preview,
            }
            for r in records
        ],
        "total_mcp_latency_ms": round(sum(r.latency_ms for r in records), 2),
        "total_duration_ms": round((time.perf_counter() - t0) * 1000, 2),
    }


async def _run(args: argparse.Namespace) -> int:
    settings = AgentSettings.from_env()
    settings.deepinfra_api_key = get_deepinfra_api_key()
    if args.model:
        settings.deepinfra_model = args.model

    extra_headers: dict[str, str] = {}
    for item in args.extra_header or []:
        if "=" not in item:
            raise SystemExit(f"Invalid --extra-header '{item}'; expected KEY=VALUE.")
        key, val = item.split("=", 1)
        extra_headers[key.strip()] = val.strip()

    allowed = set(args.allow_tools.split(",")) if args.allow_tools else None
    mcp_client = FoundryToolboxMCPClient(
        toolbox_url=args.toolbox_url,
        allowed_tools=allowed,
        extra_headers=extra_headers or None,
        screenshot_dir=args.save_screenshots_dir or None,
    )
    runner = BATAgentRunner(settings=settings, max_steps=args.max_steps)
    phase2_task = args.phase2_task or DEFAULT_PHASE2_TASK

    def _emit_live_view(sess_id: str, url: str) -> None:
        print(f"\n[LIVE_VIEW_URL] {url}", flush=True)
        print(f"[SESSION_ID]    {sess_id}\n", flush=True)

    def _emit_tool_call(rec) -> None:
        extra = f" err={rec.output_preview[:160]!r}" if rec.is_error else ""
        print(
            f"[STEP] tool={rec.tool_name} latency_ms={rec.latency_ms} is_error={rec.is_error}{extra}",
            file=sys.stderr,
            flush=True,
        )

    async with mcp_client.connect() as session:
        print("=== Phase 1: Agent opens session and pauses for HITL ===", flush=True)
        if args.phase1_task:
            phase1_obj = await runner.run_task(
                session=session,
                task=args.phase1_task,
                toolbox_url=args.toolbox_url,
                keep_session_open=True,
                on_live_view_url=_emit_live_view,
                on_tool_call=_emit_tool_call,
            )
            sess_id = phase1_obj.browser_session_id
            live_url = phase1_obj.live_view_url
        else:
            phase1_obj = await _run_deterministic_phase1(session, args.url, args.toolbox_url)
            sess_id = phase1_obj.get("browser_session_id")
            live_url = phase1_obj.get("live_view_url")

        if not sess_id:
            raise SystemExit("Phase 1 did not yield a browserSessionId.")

        if live_url:
            print(f"Live View URL: {live_url}", flush=True)
        print(f"Browser Session ID: {sess_id}", flush=True)

        wait_start = time.perf_counter()
        input(
            "\nOpen the Live View URL above, click Take Control, complete the interactive step, "
            "release control, then press ENTER to hand execution back to the agent..."
        )
        human_ms = round((time.perf_counter() - wait_start) * 1000, 2)

        print("\n=== Phase 2: Agent resumes on same browserSessionId ===", flush=True)
        phase2_res = await runner.run_task(
            session=session,
            task=phase2_task,
            toolbox_url=args.toolbox_url,
            keep_session_open=False,
            existing_session_id=sess_id,
            on_tool_call=_emit_tool_call,
        )

    combined = {
        "target_url": args.url,
        "browser_session_id": sess_id,
        "human_intervention_duration_ms": human_ms,
        "phase1": _redact_result(phase1_obj),
        "phase2": _redact_result(phase2_res),
    }
    print(json.dumps(combined, indent=2))
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(combined, indent=2) + "\n", encoding="utf-8")
        print(f"Saved sanitized HITL trace to {out_path}", file=sys.stderr)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Interactive Live View / Take Control HITL BAT runner.")
    parser.add_argument("--url", default="https://authenticationtest.com/totpChallenge/")
    parser.add_argument("--phase1-task", default="")
    parser.add_argument("--phase2-task", default="")
    parser.add_argument("--toolbox-url", default=DEFAULT_TOOLBOX_MCP_URL)
    parser.add_argument("--model", default="meta-llama/Llama-3.3-70B-Instruct-Turbo")
    parser.add_argument("--max-steps", type=int, default=12)
    parser.add_argument("--allow-tools", default="")
    parser.add_argument("--extra-header", action="append", help="Extra MCP HTTP header KEY=VALUE.")
    parser.add_argument("--save-screenshots-dir", default="", help="Directory to save image blocks.")
    parser.add_argument("--out", help="Optional path to write sanitized JSON HITL trace.")
    args = parser.parse_args()
    return asyncio.run(_run(args))


if __name__ == "__main__":
    raise SystemExit(main())
