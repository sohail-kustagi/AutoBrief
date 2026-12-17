# Day 3 Check-In Report — AutoBrief Research Study (BAT Exploration)

**Date:** 2026-12-17
**Session Recall:** `session_recall/2026-12-17_17-54-55/`
**Focus:** Integrating Browser Automation Tool (BAT) via Foundry Toolbox, Initial Browser Workflows, Session Recordings & Troubleshooting, and Architecture Reflection
**Status:** Complete

---

## 1. Summary & Completed Milestones
- **Foundry Data-Plane RBAC & Context:** Assigned `Foundry Owner` (user) and `Foundry User` (Foundry Account & Project Managed Identities) on `foundry-autobrief-sk`, initialized the `dev` `azd` environment with `AZURE_AI_PROJECT_ID` and `FOUNDRY_PROJECT_ENDPOINT`, and verified `azd ai connection list` and `azd ai toolbox list`.
- **Playwright Connection & Governed Toolbox:** Created keyless connection `pw-autobrief-conn` (`category: PlaywrightWorkspace`, `authType: ProjectManagedIdentity`, `audience: https://mcp.playwright.microsoft.com`, targeting `https://eastus.mcp.playwright.microsoft.com/playwrightworkspaces/dd58e141-3345-458d-a1ec-925fdaebf37a/mcp`) and published `autobrief-browser` Toolbox v2 (`https://foundry-autobrief-sk.services.ai.azure.com/api/projects/autobrief-proj/toolboxes/autobrief-browser/mcp?api-version=v1`).
- **Python BAT Runner & Unit Tests:** Implemented `secrets.py` (runtime Key Vault retrieval from `kv-autobrief-sk84`), `toolbox_mcp.py` (Streamable HTTP MCP client using `https://ai.azure.com/.default`, allowlist enforcement, `liveViewUrl` scrubbing), `bat_runner.py`, `scripts/run_bat_demo.py`, and `tests/test_bat_runner.py` (`8 passed in 0.98s`).
- **Live Browser Automation Workflows:** Successfully executed two end-to-end cloud browser sessions on `pw-autobrief-study` via Foundry Toolbox (`run1_azure_updates.json` and `run2_yahoo_commodities.json`), discovering all **24** BAT tools (`pw-autobrief-conn___*`).

---

## 2. Live Browser Workflows & Troubleshooting Evidence

| Workflow | Target URL | Outcome & Key Output | Tool Calls | LLM / MCP / Total Latency | Session ID |
|---|---|---|---|---|---|
| **Workflow 1: Azure Updates** | `https://azure.microsoft.com/en-us/updates/` | Extracted 5 live updates (Dec/Nov 2026) + `136,788` byte PNG screenshot | 8 calls (`create_browser_session`, `navigate`, 2x `snapshot`, `type` timeout, `wait_for`, `take_screenshot`, `close_browser_session`) | `72.56s` LLM / `86.91s` MCP / `163.44s` total | `02096489-15e4-4999-b0a1-fcf371fd543f` |
| **Workflow 2: Yahoo Finance Commodities** | `https://finance.yahoo.com/markets/commodities/` | No cookie/bot wall triggered in `eastus`; extracted `GC=F` (`3702.90`, `+1.76%`) & `CL=F` (`80.38`, `+3.13%`) + console/network diagnostics | 6 calls (`create_browser_session`, `navigate`, `snapshot`, `console_messages`, `network_requests`, `close_browser_session`) | `28.49s` LLM / `16.06s` MCP / `46.27s` total | `33ec8379-93aa-4212-b361-7927234cfcf7` |

### Observed Troubleshooting Capabilities
- **In-session diagnostics work well:** `pw-autobrief-conn___browser_console_messages` (`615.61 ms`) and `pw-autobrief-conn___browser_network_requests` (`2167.49 ms`) returned structured console warnings (`Permissions-Policy`, sandbox iframe warnings) and per-request HTTP status codes (`200` on `finance.yahoo.com` and `consent.cmp.oath.com`).
- **Action timeout latency:** When the LLM passed an invalid/guessed selector (`target: "searchbox"`) to `browser_type` because the large accessibility snapshot was truncated at 12k chars, BAT waited **61.49 seconds** before returning `ToolTimeout` with a `correlationId`. That makes bad selectors expensive in total run latency.
- **Live View link emission:** `create_browser_session` returned a signed `https://live.playwright.microsoft.com/#lv=...` URL inside the JSON payload, which `scrub_live_view_url()` extracts out-of-band so the LLM cannot alter or leak the signed fragment.

---

## 3. Session Recordings & Storage Inspection
- Checked all containers in `pwstrgrgautobriefstuad84` (`az storage container list` / `az storage blob list --auth-mode login`) and inspected `pw-autobrief-study` via ARM API (`2025-09-01`) after both completed sessions.
- **Finding / Unmet Expectation:** `playwright-artifacts` remained **empty** (`0` blobs), and `pw-autobrief-study`'s ARM properties did not expose a populated `storageUri` or reporting configuration—even though **Observability: Enabled** and `Storage Blob Data Contributor` were selected in the Azure Portal creation wizard on Day 1.
- **Implication:** BAT-via-Toolbox MCP sessions do **not** automatically persist Playwright video recordings or `.zip` traces to customer Blob Storage out of the box. Persistent visual audit proof requires explicit agent-side capture (`browser_take_screenshot` + upload to Blob Storage) or separate Playwright test-runner trace configuration.

---

## 4. Hosted Agent Choice & BAT-via-Toolbox vs. Remote MCP

### Why a Hosted Agent (vs. Prompt Agent)?
1. **Bypassing Azure Free Tier Model Quotas:** Using a custom Python Hosted Agent lets us route LLM reasoning to DeepInfra (`meta-llama/Llama-3.3-70B-Instruct-Turbo`) via an OpenAI-compatible client while keeping Foundry orchestration, Entra ID RBAC, and cloud browser execution inside Azure.
2. **Code-First Governance & Context Control:** Accessibility snapshots from real pages (Azure Updates, Yahoo Finance) easily exceed tens of thousands of characters; custom Python middleware lets us bound/prune snapshots, enforce explicit client-side tool allowlists (e.g., blocking `browser_run_code`), redact bearer tokens, and scrub signed `liveViewUrl` fragments out of LLM context.
3. **Deterministic Schema & Identity:** Keyless `DefaultAzureCredential` handles both Key Vault (`kv-autobrief-sk84`) and Foundry Toolbox (`https://ai.azure.com/.default`) without static API keys in code.

### BAT through Foundry Toolbox vs. Initial Understanding of Remote MCP
| Dimension | Initial Expectation (Direct Remote MCP) | Observed Reality (BAT via Foundry Toolbox) |
|---|---|---|
| **Endpoint & Auth Scope** | Direct connection to `https://<region>.mcp.playwright.microsoft.com/.../mcp` using `https://mcp.playwright.microsoft.com` audience | Single Foundry endpoint (`.../toolboxes/autobrief-browser/mcp?api-version=v1`) authenticated with `https://ai.azure.com/.default`; upstream Playwright credentials (`pw-autobrief-conn`) stay hidden behind `project_connection_id` |
| **Tool Discovery & Naming** | Standard flat Playwright tool names (`browser_navigate`, etc.) | Toolbox prefixes all **24** tools with the connection name (`pw-autobrief-conn___browser_navigate`), including server-side credential tools (`browser_list_secrets`, `browser_fill_secrets`) |
| **Versioning & Governance** | Static MCP URL | Immutable toolbox versions (`v1`, `v2`) promoted explicitly via `azd ai toolbox publish`, decoupling agent code from connection changes |
| **Error Transparency** | Direct HTTP/JSON-RPC errors from Playwright | Toolbox acts as a proxy and masks upstream HTTP 400 validation errors as generic MCP `-32603` ("Server returned an error response"), requiring raw `curl` inspection to diagnose |

---

## 5. Challenges, Limitations & Unmet Expectations (Day 3 Friction Log)
1. **Subscription `Owner` != Foundry Data-Plane Access:** Subscription `Owner` failed with `401 PermissionDenied` / `403 ForbiddenError` on Foundry connections and toolboxes until `Foundry Owner` was explicitly assigned on `foundry-autobrief-sk`.
2. **`azd` CLI Context Coupling:** `azd ai connection list --project-endpoint ...` failed without a local `azd` project/environment (`AZURE_AI_PROJECT_ID` required), even when `--project-endpoint` was passed explicitly.
3. **`azd ai connection create` Lacks `PlaywrightWorkspace` Support:** Passing `--kind playwright` failed with `400 Error when parsing request; unable to deserialize request body`. Creating the connection required an ARM `az rest` PUT (`category: PlaywrightWorkspace`, `target: https://eastus.mcp.playwright.microsoft.com/playwrightworkspaces/<id>/mcp`, `audience: https://mcp.playwright.microsoft.com`)—replacing `.api.` with `.mcp.` in the workspace URI.
4. **Misleading `raiPolicyName: Microsoft.Default` Example in `azd ai toolbox create --help`:** The CLI help example uses `raiPolicyName: Microsoft.Default`, and `azd ai toolbox create` accepted it on v1 without validation—yet runtime `tools/list` failed with HTTP `400` (`RAI policy name must be a fully qualified Microsoft.CognitiveServices accounts/raiPolicies ARM resource ID`), hidden behind MCP `-32603`. Removing `policies` in v2 resolved it.
5. **Toolbox Version Updates via CLI:** `azd ai toolbox create` rejects existing toolboxes and suggests `connection add`, which does not support `PlaywrightWorkspace`; creating v2 required `POST .../toolboxes/autobrief-browser/versions?api-version=v1` + `azd ai toolbox publish`.
6. **Dependency & Snapshot Friction:** `azure-identity` async (`DefaultAzureCredential`) required adding `aiohttp`, `mcp==2.3.0` uses `httpx2` + 2-tuple `streamable_http_client`, and large snapshots truncated at 12k chars caused the LLM to guess a `searchbox` ref and trigger a 61.5s `ToolTimeout`.

---

## 6. Next Steps (Day 4 Plan)
1. **Live View, Take Control & Agent Resumption:** Run a multi-turn session keeping `browserSessionId` open (`--keep-open`), emit the Live View URL for human inspection/intervention, and resume execution in the same session.
2. **Complex Multi-Step Browser Interactions:** Improve snapshot handling (increased/targeted snapshot depth or `browser_find`) and test multi-step filtering, pagination, and form interactions (e.g., GitHub Trending or Azure Updates filters without selector timeouts).
3. **Bot Detection & Automation Restrictions:** Probe sites with stricter anti-bot/Cloudflare gates (e.g., Hugging Face / CNBC / TechCrunch) and record exact HTTP/DOM/behavior responses from Azure Playwright Workspaces.
