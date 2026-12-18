# Day 4 Task Checklist — BAT Advanced Capabilities & Reliability

**Session Timestamp:** `2026-12-18_15-18-17`  
**Phase:** Day 4 — Live View/Take Control, Auth/MFA & Bot Detection, Private Access Feasibility, Reliability & Recovery

## Step 1: Day 4 Planning Artifacts
- [x] Create `session_recall/2026-12-18_15-18-17/day4_implementation_plan.md` and `day4_task_checklist.md`

## Step 2: Upgrade `agent/` & Unit Tests
- [x] Update `toolbox_mcp.py` (`recording_url`, `scrub_session_urls`, `extra_headers`, `screenshot_dir` image saving)
- [x] Update `bat_runner.py` (`truncate_tool_output`, recovery & resumption `SYSTEM_PROMPT`, `error_count` / `recovered_errors`, `existing_session_id`, `on_live_view_url`, 24k output limit, 90s LLM timeout, live `on_tool_call` callback)
- [x] Update `scripts/run_bat_demo.py` and add `scripts/run_hitl_demo.py`
- [x] Expand `tests/test_bat_runner.py` and pass `.venv/bin/pytest -v` 100% (`13 passed in 0.74s`)

## Step 3: Automated Live Cloud Experiments & Probes
- [x] Experiment 1: Session artifacts header (`x-ms-enable-sessionartifacts: Enabled`) & `browser_list_secrets` probe (Toolbox vs. Direct Remote MCP) -> `probe_headers_secrets.json`
- [x] Experiment 2: Complex multi-step authenticated portal (`https://www.saucedemo.com/`) -> `run1_saucedemo_multistep.json`
- [x] Experiment 3: Reliability & recovery edge cases (`https://the-internet.herokuapp.com/`) -> `run2_recovery_edge_cases.json`
- [x] Experiment 4: Observational bot-detection & fingerprint matrix -> `run3_bot_detection_matrix.json`
- [x] Experiment 5: Private website access & Secret Store Azure prerequisites check -> `private_access_feasibility.json`

## Step 4: Hosted Agent Deployment, Secret Store RBAC & Interactive HITL
- [x] Build self-contained `hosted_agent/` (`azure-ai-agentserver-responses==2.1.0` + Key Vault + DeepInfra + Foundry Toolbox MCP) and verify locally (`200 OK` in `42.48s`)
- [x] Deploy `autobrief-bat-agent:1` to Microsoft Foundry (`azd deploy`, `codeConfiguration` `python_3_13`, `remote_build`), wire `Key Vault Secrets User` + `Foundry User` onto instance MI (`6255ebfe-e8b8-4da9-afc3-a0b7cfc645d0`), and execute live cloud BAT invocation (`Hello World!`, `7` calls, `0` errors) -> `run5_hosted_agent_deployment.json`
- [x] Assign `Key Vault Secrets User` on `kv-autobrief-sk84` to `pw-autobrief-study` MI (`7df6f3fe-3d20-4e4d-b9f4-385a82f6aa75`) and probe Secret Store APIs -> `secret_store_check.json`
- [x] Execute interactive Live View -> Take Control -> Agent Resumption run (`scripts/run_hitl_demo.py`) with user -> `run4_hitl_totp.json` + `screenshots_hitl_v2/shot_1.png` (and Attempt 1 idle-TTL diagnostic `run4_hitl_attempt1_diagnostic.json`)
- [x] Run Hosted Agent apples-to-apples comparison (`azd ai agent invoke autobrief-bat-agent` on `finance.yahoo.com/markets/commodities/`) -> `run6_hosted_agent_yahoo.json`
- [x] Execute end-to-end Private Website Access experiment (`vnet-autobrief-priv` + `pw-autobrief-priv` vs public `pw-autobrief-study` control + temporary `aci-autobrief-priv` cleanup) -> `run7_private_website_access.json` + `screenshots_private/shot_1.png`
- [x] Populate Day 4 check-in report (`day4_checkin_report.md` & `docs/checkins/day-4.md`), audit for zero secrets, commit, and push to `origin/main`
