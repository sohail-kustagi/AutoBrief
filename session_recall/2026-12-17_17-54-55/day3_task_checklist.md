# Day 3 Task Checklist — BAT Integration via Foundry Toolbox

**Session Timestamp:** `2026-12-17_17-54-55`
**Phase:** Day 3 — Integrate BAT through Foundry Toolbox & Execute Initial Browser Workflow

## Step 2: Foundry Data-Plane RBAC & Project Context
- [x] Assign `Foundry Owner` on `foundry-autobrief-sk` to signed-in user (`cecdec55-b5e4-4f99-b105-ce8650489401`)
- [x] Assign `Foundry User` on `foundry-autobrief-sk` to Foundry Account & Project Managed Identities
- [x] Set active project context (`azd env` `AZURE_AI_PROJECT_ID` / `FOUNDRY_PROJECT_ENDPOINT`) and verify `azd ai connection list` / `azd ai toolbox list`

## Step 3: Playwright Connection & Published Foundry Toolbox
- [x] Create Playwright connection (`pw-autobrief-conn`, `PlaywrightWorkspace`, `ProjectManagedIdentity`) in `autobrief-proj` and document exact schema/CLI behavior
- [x] Create & publish `autobrief-browser` Toolbox v2 (`infra/toolbox/autobrief-browser-toolbox.yaml`)
- [x] Verify MCP `tools/list` discovery against the Toolbox MCP endpoint using Entra ID token (`https://ai.azure.com/.default`) — 24 prefixed `pw-autobrief-conn___*` tools discovered

## Step 4: Lean BAT-via-Toolbox Python Runner (`agent/`)
- [x] Install `azure-identity`, `aiohttp`, `azure-keyvault-secrets`, `azure-storage-blob`, and `mcp==2.3.0` into `agent/.venv`
- [x] Implement `secrets.py`, `toolbox_mcp.py`, `bat_runner.py`, and `scripts/run_bat_demo.py`
- [x] Add `tests/test_bat_runner.py` and pass `pytest -v` 100% (`8 passed in 0.98s`)

## Step 5: Live Browser Workflows & Session Recordings
- [x] Execute Workflow 1: Azure Updates (`https://azure.microsoft.com/en-us/updates/`) — extracted 5 live updates (`session 02096489-15e4-4999-b0a1-fcf371fd543f`, `run1_azure_updates.json`)
- [x] Execute Workflow 2: Yahoo Finance Commodities (`https://finance.yahoo.com/markets/commodities/`) — extracted `GC=F` & `CL=F` + console/network diagnostics (`session 33ec8379-93aa-4212-b361-7927234cfcf7`, `run2_yahoo_commodities.json`)
- [x] Inspect Blob storage (`pwstrgrgautobriefstuad84`) & Playwright Workspace properties (`2025-09-01`) for session recordings & troubleshooting artifacts

## Step 6: Day 3 Study Check-In Report & Push
- [x] Populate `day3_checkin_report.md` and `docs/checkins/day-3.md` (including Hosted Agent rationale & BAT-via-Toolbox vs. Remote MCP analysis)
- [x] Audit `git diff` for zero secrets, commit, and push to `origin/main`
