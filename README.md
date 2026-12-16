# AutoBrief

AutoBrief is a reusable, scheduled browser automation agent built on Azure for a 5-day research study. It automates daily web research and portal checks using **Microsoft Foundry Hosted Agents**, **Foundry Toolbox (Browser Automation Tool / BAT)**, **Azure Playwright Workspaces**, **DeepInfra** (OpenAI-compatible LLM inference), **Azure Functions**, **Azure Cosmos DB**, **Azure Blob Storage**, **Azure Logic Apps**, **Azure Communication Services (Email)**, and **Azure Static Web Apps**.

---

## Architecture Overview (4 Layers)

1. **Trigger & Configuration:** Azure Static Web Apps (Playbook Config UI) -> Azure Cosmos DB -> Microsoft Foundry Routines (daily schedule trigger).
2. **Microsoft Foundry (Hosted Agent & Toolbox):** Python Hosted Agent (Microsoft Agent Framework) loads playbooks/baselines, reasons via DeepInfra API, and calls BAT over the Foundry Toolbox MCP endpoint with centralized allowlists and approval gates.
3. **Managed Cloud Browser & Security:** Azure Playwright Workspaces runs isolated cloud Chromium sessions using Entra ID RBAC and Key Vault server-side secret injection, with human Live View, Take Control, and approvals.
4. **Processing, Audit & Delivery:** Playwright saves session recordings/screenshots to Azure Blob Storage (paired with Foundry Replay & Application Insights); Azure Functions validates JSON, enriches live API quotes, and diffs against Cosmos DB baselines; Azure Logic Apps + ACS Email deliver HTML daily briefs; and the agent pre-fills Portal B (Azure Static Web Apps) under supervision.

---

## Repository Layout

```text
AutoBrief/
├── docs/
│   └── checkins/          # Daily research study check-in reports (day-1.md .. day-5.md)
├── session_recall/        # Timestamped session artifacts & implementation plans
├── infra/                 # Azure resource inventory, RBAC notes, and Bicep/azd IaC
├── agent/                 # Foundry Hosted Agent (Python 3.12, DeepInfra, schemas, tests)
├── functions/             # Azure Functions Python v2 (validation, quotes, Cosmos DB diffing)
├── workflows/             # Azure Logic Apps (HTML report formatting & ACS Email dispatch)
├── web/                   # Azure Static Web Apps (Playbook Config UI + Portal B dashboard)
└── playbooks/             # Versioned JSON playbook definitions
```

---

## 5-Day Research Study Schedule

| Day | Phase | Focus | Check-In |
|-----|-------|-------|----------|
| Day 1 | Phase 1 | Initialization, local tooling (`az`, `azd`, `func`), repo & cloud foundation | [day-1.md](docs/checkins/day-1.md) |
| Day 2 | Phase 2 | Foundry Hosted Agent + BAT via Toolbox + Playwright Workspaces | [day-2.md](docs/checkins/day-2.md) |
| Day 3 | Phase 3 | Cosmos DB baselines, Azure Functions diffing, Static Web Apps UI (Portal A & B) | [day-3.md](docs/checkins/day-3.md) |
| Day 4 | Phase 4 | HITL Live View / Take Control, Toolbox approvals, Routines, Logic Apps + ACS Email | [day-4.md](docs/checkins/day-4.md) |
| Day 5 | Phase 5 | End-to-end hardening, security audit, App Insights telemetry & final evaluation | [day-5.md](docs/checkins/day-5.md) |

---

## Phase 1 Quickstart (Local)

```bash
# Run agent unit tests
cd agent
.venv/bin/pytest -v

# Check DeepInfra connectivity (requires DEEPINFRA_API_KEY in environment)
export DEEPINFRA_API_KEY="<your-key>"
.venv/bin/python scripts/test_deepinfra.py

# Authenticate to Azure for cloud provisioning
az login
azd auth login
```
