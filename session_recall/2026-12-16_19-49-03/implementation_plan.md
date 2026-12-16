# AutoBrief — Architecture & 5-Day Implementation Plan

**Created:** 2026-12-16 19:49:03 IST
**Workspace:** `/home/cipher/AutoBrief`
**Reference Documents:**
- `AutoBrief Architecture & Overview  with Microsoft BAT.pdf`
- `system architecture for autobreif.pdf`

---

## 1. Architecture Summary (4 Core Layers)

AutoBrief is a reusable, scheduled browser automation agent built on Azure for a 5-day research study. It replaces manual daily research and repetitive portal checks using governed cloud browser execution, human-in-the-loop supervision, deterministic verification/diffing, and automated email delivery.

1. **Layer 1 — Trigger & Configuration:**
   - **Azure Static Web Apps (Playbook & Interest Config UI):** Users configure topics of interest, target portals, and schedules.
   - **Azure Cosmos DB:** Stores playbook definitions, user interest profiles/email preferences, and previous run outputs (baselines).
   - **Microsoft Foundry Routines:** Triggers the Foundry Hosted Agent automatically on a daily schedule.

2. **Layer 2 — Microsoft Foundry (Hosted Agent & Toolbox):**
   - **Foundry Hosted Agent (Microsoft Agent Framework, Python):** Loads the active playbook and prior baseline state, performs LLM reasoning, and emits structured extraction payloads.
   - **DeepInfra API (OpenAI-compatible LLM inference):** Provides LLM reasoning while bypassing Azure Free Tier model quota limits, keeping orchestration, browser execution, and governance inside Azure.
   - **Foundry Toolbox (Browser Automation Tool / BAT):** Exposes BAT over a versioned MCP endpoint with centralized connection identity, tool allowlists, and approval gates.
   - **Foundry Replay & Azure Monitor / App Insights:** Captures agent/tool-call traces, execution telemetry, and browser session logs.

3. **Layer 3 — Managed Cloud Browser & Security:**
   - **Azure Playwright Workspaces:** Provisions isolated cloud Chromium sessions on demand behind BAT.
   - **Microsoft Entra ID & Azure Key Vault:** Provides keyless least-privilege RBAC authentication between Foundry, Toolbox, Playwright Workspaces, and Storage, plus domain-allowlisted server-side credential injection so secrets never reach the AI model.
   - **Human Supervisor (Live View, Take Control & Approvals):** Enables real-time observation, manual intervention for CAPTCHAs/MFA/logins, and explicit approval for sensitive actions (e.g., supervised Portal B form pre-fill).

4. **Layer 4 — Processing, Audit & Delivery:**
   - **Azure Blob Storage:** Persists Playwright session recordings, screenshots, and traces for visual auditability.
   - **Azure Functions:** Performs deterministic JSON schema validation, live API quote enrichment, and yesterday-vs-today baseline diffing in Cosmos DB.
   - **Azure Static Web Apps (Briefing Dashboard / Portal B):** Renders verified brief history with visual proof links and serves as a controlled target site for testing supervised form pre-fill.
   - **Azure Logic Apps & Azure Communication Services (Email):** Formats and dispatches the personalized HTML daily brief directly to the subscriber's inbox.

---

## 2. 5-Day Phased Implementation Plan

### Phase 1 (Day 1): Initialization, Tooling & Cloud Foundation
- **Local setup:** Initialize Git repository, monorepo folder layout (`docs/checkins`, `infra`, `agent`, `functions`, `workflows`, `web`, `playbooks`), 5-day check-in templates, Python 3.12 agent package (`uv`), Pydantic schemas, DeepInfra client, and unit tests.
- **CLI tooling:** Install `az`, `azd` (+ `azure.ai.agents` extension), and `func` user-locally.
- **Cloud foundation (post-auth):** Authenticate (`az login` / `azd auth login`), verify region support across Foundry Hosted Agents, Toolboxes, Routines, and Playwright Workspaces, provision core Azure resources with Entra ID RBAC, store DeepInfra API key in Key Vault, and run a live DeepInfra smoke test.
- **Day 1 Check-In Deliverable:** Provisioned resource & RBAC inventory, CLI/unit-test verification logs, region selection notes, and Day 1 setup friction/time log.

### Phase 2 (Day 2): Core Hosted Agent + BAT via Foundry Toolbox
- Implement the Python **Microsoft Agent Framework** Hosted Agent (playbook loader, DeepInfra LLM client, structured extraction schema, and Foundry Toolbox MCP connection).
- Configure BAT inside Foundry Toolbox with explicit tool allowlists and versioning.
- Execute live cloud browser runs in Azure Playwright Workspaces against 1–2 real target sites (navigate, filter, extract structured JSON).
- Verify recordings/screenshots persist in Azure Blob Storage and traces appear in Foundry Replay & Application Insights.
- **Day 2 Check-In Deliverable:** Live extracted JSON payload, Foundry Replay trace screenshot, Blob Storage visual proof links, and initial latency metrics.

### Phase 3 (Day 3): Deterministic Backend, Diffing & Web UI (Portal A & Portal B)
- Define Cosmos DB containers (`playbooks`, `profiles`, `runs`).
- Implement Azure Functions pipeline: schema validation, deterministic live API quote enrichment, and yesterday-vs-today diffing.
- Build and deploy Azure Static Web Apps with Playbook Config UI and Briefing Dashboard / Portal B (with visual proof links and a controlled form target for pre-fill testing).
- **Day 3 Check-In Deliverable:** Run 1 vs. Run 2 diff output, validated/enriched payload logs, and Static Web App screenshots.

### Phase 4 (Day 4): Human-in-the-Loop Supervision, Scheduling & Email Delivery
- Configure Foundry Toolbox approval gates and validate Playwright Live View & Take Control on Portal B (plus Key Vault domain-allowlisted credential injection).
- Configure Microsoft Foundry Routines for automated daily scheduled runs.
- Provision Azure Communication Services (Email) with an Azure-managed domain and wire Azure Logic Apps to send HTML daily briefs.
- **Day 4 Check-In Deliverable:** Evidence of gated approval + Live View / Take Control intervention, scheduled Routine trigger log, and delivered HTML email screenshot.

### Phase 5 (Day 5): End-to-End Hardening, Study Telemetry & Final Evaluation
- Run multi-playbook end-to-end verification across markets, news, and Portal B pre-fill scenarios.
- Audit error handling, retries, and security boundaries (confirming secrets never appear in prompts, traces, or logs).
- Export consolidated Application Insights & Foundry Replay metrics (success rate, step latency breakdown, browser error rate, HITL intervention count).
- Finalize repository documentation, runbook, and 5-day study findings report.
- **Day 5 Check-In Deliverable:** Final evaluation summary, telemetry tables, governance/RBAC checklist, and UX/DX study findings.
