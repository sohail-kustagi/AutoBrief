# Day 4 Implementation Plan — BAT Advanced Capabilities & Reliability

**Date:** 2026-12-18  
**Session Recall:** `session_recall/2026-12-18_15-18-17/`  
**Phase:** Day 4 — Live View / Take Control + Resumption, Auth/MFA & Bot Detection, Private Website Access Feasibility, and Reliability / Recovery

---

## Alignment with Researcher Feedback (Post-Day 3)
1. **Live View, Take Control & Agent Resumption:** Upgrade `agent/` to capture `liveViewUrl` and `recordingUrl` out-of-band, expose `--resume-session-id`, and provide `scripts/run_hitl_demo.py` for an interactive two-phase handoff on a single `browserSessionId`.
2. **Authentication, MFA & Bot Detection:** Test `browser_list_secrets` / Secret Store header behavior, execute a multi-step authenticated portal flow (`saucedemo.com`), run an observational bot-detection & WebDriver fingerprint matrix across diagnostic and public sites, and prepare an interactive TOTP MFA Take Control target (`authenticationtest.com/totpChallenge/`).
3. **Private Website Access Feasibility:** Inspect `pw-autobrief-study` `2026-11-10-preview` networking/secret properties (`subnetId`, `webBotAuth`, `sessionArtifacts`), Azure resource provider registrations (`Microsoft.Network`, `Microsoft.App`), `CloudNativeTesting` SP presence, and Key Vault RBAC prerequisites.
4. **Reliability & Recovery in Complex Workflows:** Improve snapshot truncation (`truncate_tool_output` head+tail), strengthen recovery prompts (`browser_find`, `browser_handle_dialog`, `browser_tabs`, `browser_wait_for`), track `error_count` & `recovered_errors`, and run multi-step checkout + dynamic loading / JS dialog / multi-tab edge-case workflows.

---

## Deliverables
- Code upgrades in `agent/src/autobrief_agent/{toolbox_mcp.py,bat_runner.py}`, `agent/scripts/{run_bat_demo.py,run_hitl_demo.py}`, and `agent/tests/test_bat_runner.py`.
- Experiment traces in `session_recall/2026-12-18_15-18-17/`:
  - `probe_headers_secrets.json`
  - `run1_saucedemo_multistep.json` + `screenshots_saucedemo/`
  - `run2_recovery_edge_cases.json`
  - `run3_bot_detection_matrix.json`
  - `private_access_feasibility.json`
- Interactive HITL Live View / Take Control run (executed with user participation) + Day 4 check-in report (`docs/checkins/day-4.md`).
