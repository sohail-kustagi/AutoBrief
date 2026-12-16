# AutoBrief Azure Infrastructure Inventory

Non-secret resource metadata is stored in [resources.json](resources.json).

## Provisioned Day 1 Resources (`rg-autobrief-study`)

| Component | Name | Region | Notes / Endpoint |
|---|---|---|---|
| Microsoft Foundry Account | `foundry-autobrief-sk` | `eastus` | System-assigned MI `6ba6a69e-0e9a-49b7-b3ca-6d98223193e7` |
| Microsoft Foundry Project | `autobrief-proj` | `eastus` | `https://foundry-autobrief-sk.services.ai.azure.com/api/projects/autobrief-proj` (MI `8f7b9114-7475-48c5-b85b-70fdb0100d22`) |
| Azure Playwright Workspaces | `pw-autobrief-study` | `eastus` | `https://eastus.api.playwright.microsoft.com/playwrightworkspaces/dd58e141-3345-458d-a1ec-925fdaebf37a` (`localAuth: Disabled`) |
| Azure Blob Storage | `pwstrgrgautobriefstuad84` | `eastus` | Container: `playwright-artifacts` |
| Azure Key Vault | `kv-autobrief-sk84` | `eastus` | `https://kv-autobrief-sk84.vault.azure.net/` (`enableRbacAuthorization: true`) |
| Azure Cosmos DB (Serverless) | `cosmos-autobrief-sk85` | `eastus2` | `https://cosmos-autobrief-sk85.documents.azure.com:443/` — DB `autobrief` (`playbooks`, `profiles`, `runs`); deployed to `eastus2` due to `eastus` capacity restriction |
| Log Analytics Workspace | `law-autobrief-study` | `eastus` | Backs Application Insights |
| Application Insights | `appi-autobrief` | `eastus` | `appId: e2071d20-9de9-412a-8339-7f6f60643723` |

### Planned for Days 2–4
- **Day 2:** Azure Container Registry (provider `Microsoft.ContainerRegistry` registered) + Hosted Agent deployment + Foundry Toolbox (BAT)
- **Day 3:** Azure Functions (Python v2) + Azure Static Web Apps (Playbook Config UI & Portal B)
- **Day 4:** Azure Logic Apps + Azure Communication Services (Email with Azure-managed domain)

---

## Verified Entra ID RBAC Assignments (Keyless Least-Privilege)

| Target Resource | Role | Principal(s) |
|---|---|---|
| `pw-autobrief-study` | `Playwright Workspace Owner` | Signed-in User (`cecdec55-b5e4-4f99-b105-ce8650489401`) |
| `pw-autobrief-study` | `Playwright Workspace Contributor` | Foundry Account MI (`6ba6a69e-...`), Foundry Project MI (`8f7b9114-...`) |
| `pwstrgrgautobriefstuad84` | `Storage Blob Data Contributor` | Playwright MI (`7df6f3fe-...`), User (`cecdec55-...`), Foundry Account MI (`6ba6a69e-...`), Foundry Project MI (`8f7b9114-...`) |
| `kv-autobrief-sk84` | `Key Vault Secrets Officer` | Signed-in User (`cecdec55-b5e4-4f99-b105-ce8650489401`) |
| `kv-autobrief-sk84` | `Key Vault Secrets User` | Foundry Account MI (`6ba6a69e-...`), Foundry Project MI (`8f7b9114-...`) |
| `cosmos-autobrief-sk85` (SQL data-plane `/`) | `Cosmos DB Built-in Data Contributor` (`00000000-0000-0000-0000-000000000002`) | User (`cecdec55-...`), Foundry Account MI (`6ba6a69e-...`), Foundry Project MI (`8f7b9114-...`) |
