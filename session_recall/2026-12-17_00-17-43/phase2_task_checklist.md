# Phase 2 Task Checklist

**Session Timestamp:** `2026-12-17_00-17-43`
**Phase:** Day 2 — Core Hosted Agent + BAT via Foundry Toolbox

## Step 2.1: Foundry Data-Plane RBAC & Observability
- [ ] Assign `Foundry Owner` on `foundry-autobrief-sk` to signed-in user (`cecdec55-b5e4-4f99-b105-ce8650489401`)
- [ ] Assign `Foundry User` on `foundry-autobrief-sk` to Foundry Account & Project Managed Identities
- [ ] Set active Foundry project context (`azd ai project set`) and verify `azd ai connection list` / `azd ai toolbox list`
- [ ] Connect `appi-autobrief` to `autobrief-proj` for Foundry Replay & OpenTelemetry tracing

## Step 2.2: Playwright Connection & Versioned Foundry Toolbox
- [ ] Create Foundry connection `pw-autobrief-conn` to `pw-autobrief-study` using keyless Entra ID (`project-managed-identity`)
- [ ] Author `infra/toolbox/autobrief-browser-toolbox.yaml` with BAT tool + RAI policy
- [ ] Create & publish `autobrief-browser` Toolbox v1 and capture runtime MCP endpoint
- [ ] Verify MCP `tools/list` discovery with Entra ID token (`https://ai.azure.com/.default`)

## Step 2.3: Python Hosted Agent Package (`agent/`)
- [ ] Add `agent-framework`, Azure SDKs (`identity`, `keyvault-secrets`, `storage-blob`, `monitor-opentelemetry`), and `mcp` to `agent/pyproject.toml`
- [ ] Implement `secrets.py` (Key Vault runtime loader, zero `.env` files)
- [ ] Implement `toolbox_mcp.py` (`MCPStreamableHTTPTool` + explicit tool allowlists + latency metrics)
- [ ] Implement `runner.py` (`AutoBriefRunner` with DeepInfra + structured `ExtractionPayload` output)
- [ ] Implement `artifacts.py` (Blob proof persistence) and `telemetry.py` (App Insights / `trace_id`)
- [ ] Implement `server.py`, `agent/Dockerfile`, and root `azure.yaml` for Hosted Agent container
- [ ] Add second live public playbook (`playbooks/tech_ai_news.json`)

## Step 2.4: Live Cloud Browser Runs
- [ ] Run `playbooks/markets_futures.json` via BAT + `pw-autobrief-study`
- [ ] Run `playbooks/tech_ai_news.json` via BAT + `pw-autobrief-study`
- [ ] Verify recordings/screenshots in `pwstrgrgautobriefstuad84/playwright-artifacts` and traces in Foundry Replay / `appi-autobrief`

## Step 2.5: Containerize & Deploy Hosted Agent
- [ ] Provision Azure Container Registry (`acrautobriefsk84` in `eastus`) + `AcrPull` RBAC
- [ ] Deploy Hosted Agent (`azd deploy`) to `foundry-autobrief-sk/autobrief-proj` and verify `azd ai agent invoke`

## Step 2.6: Verification, Audit & Day 2 Report
- [ ] Expand unit tests (mocked MCP, runner, secret isolation, Blob artifacts) and pass `pytest -v` 100%
- [ ] Audit `git diff` for zero secrets and push Phase 2 changes to `origin/main`
- [ ] Populate `day2_checkin_report.md` and `docs/checkins/day-2.md` with live evidence & latency metrics
