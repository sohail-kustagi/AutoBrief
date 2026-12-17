# Phase 2 Implementation Plan — Core Hosted Agent + BAT via Foundry Toolbox

**Created:** 2026-12-17 00:17:43 IST
**Session Recall:** `session_recall/2026-12-17_00-17-43/`
**Phase:** Day 2 — Microsoft Foundry Hosted Agent, Foundry Toolbox (BAT), Azure Playwright Workspaces & Observability

---

## 1. Objective

Build, test, and deploy the Python **Microsoft Agent Framework** Hosted Agent wired to:
- **DeepInfra** (`https://api.deepinfra.com/v1/openai`, `meta-llama/Llama-3.3-70B-Instruct-Turbo`) for OpenAI-compatible LLM reasoning, with credentials fetched securely at runtime from **Azure Key Vault** (`kv-autobrief-sk84`),
- **Foundry Toolbox MCP endpoint** (`https://foundry-autobrief-sk.services.ai.azure.com/api/projects/autobrief-proj/toolboxes/autobrief-browser/mcp?api-version=v1`) exposing the **Browser Automation Tool (BAT)** with explicit tool allowlists and versioning,
- **Azure Playwright Workspaces** (`pw-autobrief-study`, dataplane `https://eastus.api.playwright.microsoft.com/playwrightworkspaces/dd58e141-3345-458d-a1ec-925fdaebf37a`) running isolated cloud Chromium sessions via keyless Entra ID RBAC,
- **Azure Blob Storage** (`pwstrgrgautobriefstuad84/playwright-artifacts`) for session recordings, screenshots, and extracted JSON proof artifacts, and
- **Foundry Replay & Application Insights** (`appi-autobrief`) for end-to-end OpenTelemetry and tool-call trace observability.

---

## 2. Verified Environment & Pre-Check Findings

- **Subscription & Resource Group:** `2d2d77f2-c699-40d5-b404-94b5a2e42f8f` / `rg-autobrief-study`
- **Provisioned Foundation:**
  - Microsoft Foundry Account & Project: `foundry-autobrief-sk` (`eastus`, MI `6ba6a69e-0e9a-49b7-b3ca-6d98223193e7`) / `autobrief-proj` (MI `8f7b9114-7475-48c5-b85b-70fdb0100d22`)
  - Playwright Workspace: `pw-autobrief-study` (`eastus`, `localAuth: Disabled`, `regionalAffinity: Enabled`)
  - Blob Storage: `pwstrgrgautobriefstuad84` (`eastus`, container `playwright-artifacts`)
  - Key Vault: `kv-autobrief-sk84` (`eastus`, secret `deepinfra-api-key`)
  - Application Insights: `appi-autobrief` (`eastus`, `appId: e2071d20-9de9-412a-8339-7f6f60643723`)
  - Cosmos DB (Serverless): `cosmos-autobrief-sk85` (`eastus2`, DB `autobrief` with `playbooks`, `profiles`, `runs`)
  - Registered Providers & CLI Extensions: `Microsoft.ContainerRegistry` (`Registered`), `azd ai` (`agent`, `connection`, `inspector`, `project`, `toolbox` `1.1.1`).
- **Important Pre-Check Finding (Foundry Data-Plane RBAC):**
  Probing `azd ai connection list` and `azd ai toolbox list` showed that subscription `Owner` does **not** grant Foundry data-plane permissions (`Microsoft.CognitiveServices/accounts/AIServices/connections/read` and `agents/read` returned `401 Unauthorized` / `403 Forbidden`). Step 2.1 must assign `Foundry Owner` and `Foundry User` on `foundry-autobrief-sk` before creating connections or toolboxes.

---

## 3. Detailed Execution Steps

### Step 2.1 — Foundry Data-Plane RBAC, Project Context & App Insights Link
1. Assign `Foundry Owner` on `foundry-autobrief-sk` to the signed-in user (`cecdec55-b5e4-4f99-b105-ce8650489401`).
2. Assign `Foundry User` on `foundry-autobrief-sk` to the Foundry Account MI (`6ba6a69e-0e9a-49b7-b3ca-6d98223193e7`) and Foundry Project MI (`8f7b9114-7475-48c5-b85b-70fdb0100d22`).
3. Set the active project context via `azd ai project set https://foundry-autobrief-sk.services.ai.azure.com/api/projects/autobrief-proj` and confirm `azd ai connection list` and `azd ai toolbox list` succeed (retrying briefly for RBAC propagation).
4. Link `appi-autobrief` to `autobrief-proj` for Foundry Replay and OpenTelemetry tracing.

### Step 2.2 — Playwright Connection & Versioned Foundry Toolbox (BAT)
1. Create Foundry project connection `pw-autobrief-conn` pointing to `pw-autobrief-study` (`https://eastus.api.playwright.microsoft.com/playwrightworkspaces/dd58e141-3345-458d-a1ec-925fdaebf37a`) using keyless Entra ID (`project-managed-identity`) and verify with `azd ai connection list`.
2. Author `infra/toolbox/autobrief-browser-toolbox.yaml` defining the Browser Automation Tool (`browser_automation`, with schema fallback check for `browser_automation_preview` if required by the project API) bound to `pw-autobrief-conn`, including governance metadata and Responsible AI policy (`Microsoft.Default`).
3. Create and publish version `1` of the toolbox:
   - `azd ai toolbox create autobrief-browser --from-file infra/toolbox/autobrief-browser-toolbox.yaml`
   - `azd ai toolbox publish autobrief-browser 1`
   - `azd ai toolbox show autobrief-browser`
   - Target consumer MCP endpoint:
     `https://foundry-autobrief-sk.services.ai.azure.com/api/projects/autobrief-proj/toolboxes/autobrief-browser/mcp?api-version=v1`
4. Smoke-test MCP `tools/list` discovery against the Toolbox endpoint using an Entra ID Bearer token (`https://ai.azure.com/.default`).

### Step 2.3 — Python Microsoft Agent Framework Hosted Agent (`agent/`)
1. Update `agent/pyproject.toml` with `agent-framework`, `azure-identity`, `azure-keyvault-secrets`, `azure-storage-blob`, `azure-monitor-opentelemetry`, `opentelemetry-sdk`, and `mcp`.
2. Implement core modules under `agent/src/autobrief_agent/`:
   - `secrets.py`: Runtime Key Vault loader (`kv-autobrief-sk84` → `deepinfra-api-key`) via `DefaultAzureCredential` with process env fallback (no `.env` files; secrets never logged or exposed to the LLM).
   - `toolbox_mcp.py`: `MCPStreamableHTTPTool` client authenticating with Entra ID Bearer token (`https://ai.azure.com/.default`), enforcing explicit tool allowlists and capturing per-tool latency telemetry.
   - `runner.py`: Playbook-driven `AutoBriefRunner` combining Microsoft Agent Framework `Agent`, `OpenAIChatClient` (DeepInfra `https://api.deepinfra.com/v1/openai`), and Toolbox MCP tools to navigate live sites, apply filters, and output Pydantic-validated `ExtractionPayload` JSON.
   - `artifacts.py`: Persists run JSON and screenshot/recording references to `pwstrgrgautobriefstuad84/playwright-artifacts` using Entra ID RBAC (`DefaultAzureCredential`).
   - `telemetry.py`: Configures OpenTelemetry export to `appi-autobrief` and stamps `trace_id` onto every `ExtractionPayload`.
   - `server.py` + `agent/Dockerfile` + root `azure.yaml`: Hosted Agent container entrypoint supporting `azd ai agent run` (local runtime against cloud Toolbox) and `azd deploy` (Hosted Agent on Foundry).
3. Add a second live public playbook (`playbooks/tech_ai_news.json`) alongside `playbooks/markets_futures.json`.

### Step 2.4 — Live End-to-End Cloud Browser Runs (1–2 Target Sites)
1. Execute `playbooks/markets_futures.json` and `playbooks/tech_ai_news.json` through the Foundry Toolbox BAT MCP endpoint driving `pw-autobrief-study`.
2. Verify structured `ExtractionPayload` JSON output, session recordings/screenshots in `pwstrgrgautobriefstuad84/playwright-artifacts`, and agent/tool-call traces in Foundry Replay & `appi-autobrief`.

### Step 2.5 — Containerize & Deploy Hosted Agent to Foundry
1. Provision Azure Container Registry (`acrautobriefsk84` in `eastus`) with `AcrPull` RBAC for the Foundry Managed Identity.
2. Deploy the Hosted Agent container to `foundry-autobrief-sk/autobrief-proj` (`azd deploy`) and verify remote execution via `azd ai agent invoke`.

### Step 2.6 — Testing, Security Audit & Day 2 Check-In Report
1. Expand `agent/tests/` with mocked MCP tool-call, playbook runner, Key Vault secret-isolation, and Blob proof-link tests (`pytest -v` 100% passing).
2. Audit `git diff` to guarantee zero secrets or `.env` files are tracked.
3. Update `day2_checkin_report.md` and `docs/checkins/day-2.md` with extracted JSON payloads, latency breakdown (LLM vs. BAT/Playwright), Foundry Replay trace IDs, Blob artifact paths, and research study friction findings.

---

## 4. Key Risks & Mitigations

| Risk | Mitigation |
|---|---|
| **Foundry RBAC propagation delay (~1–2 min)** | Verify `azd ai connection list` / `azd ai toolbox list` with retry after assigning `Foundry Owner` before creating connections or toolboxes. |
| **BAT tool schema variance (`browser_automation` vs. `browser_automation_preview`)** | Validate exact connection `kind` (`PlaywrightWorkspace`) and tool `type` against live Foundry API responses during Step 2.2. |
| **DeepInfra tool-calling JSON reliability** | Default to `meta-llama/Llama-3.3-70B-Instruct-Turbo`; keep `Qwen/Qwen2.5-72B-Instruct` as tested fallback if tool-call formatting flakes. |
| **Anti-bot / consent banners on live finance portals** | Handle consent banners gracefully or pair with a clean public finance/news target while documenting real-world browser friction for the study. |
