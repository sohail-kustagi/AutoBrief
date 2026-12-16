# AutoBrief Azure Infrastructure Inventory

This folder will hold the `azure.yaml` and Bicep templates provisioned via `azd`.

## Core Azure Resources (Day 1 Provisioning)
1. **Resource Group** (`rg-autobrief-study`)
2. **Microsoft Foundry Project** (Hosted Agents runtime, Foundry Toolbox MCP endpoint, Foundry Routines, Foundry Replay)
3. **Azure Container Registry (ACR)** (Hosted Agent container images)
4. **Azure Playwright Workspaces** (Managed isolated cloud Chromium sessions behind BAT)
5. **Azure Cosmos DB (NoSQL)** (`playbooks`, `profiles`, `runs` containers)
6. **Azure Blob Storage** (Playwright session recordings, screenshots, and traces)
7. **Azure Key Vault** (DeepInfra API key + domain-allowlisted portal credentials)
8. **Azure Monitor / Application Insights** (OpenTelemetry traces, latency, browser errors)
9. **Azure Functions (Python v2)** (Day 3: JSON validation, live quote enrichment, baseline diffing)
10. **Azure Static Web Apps** (Day 3: Playbook Config UI & Briefing Dashboard / Portal B)
11. **Azure Logic Apps & Azure Communication Services (Email)** (Day 4: HTML brief formatting & dispatch using an Azure-managed domain)

## Required Entra ID RBAC Assignments (Keyless Least-Privilege)
- **Foundry Hosted Agent Managed Identity**:
  - `Cognitive Services User` / Foundry Toolbox Consumer on the Foundry Project
  - `Cosmos DB Built-in Data Contributor` on Cosmos DB
  - `Storage Blob Data Contributor` on Blob Storage
  - `Key Vault Secrets User` on Key Vault (scoped to non-model server-side injection / runtime secrets)
- **Azure Playwright Workspaces**:
  - `Playwright Workspace Contributor` / Runner role for the Foundry Toolbox / BAT connection identity
  - `Storage Blob Data Contributor` on the audit Blob Storage account
