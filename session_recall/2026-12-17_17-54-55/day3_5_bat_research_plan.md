# Day 3–5 BAT Research Study Plan (Re-Scoped per Researcher Directive)

**Created:** 2026-12-17 17:54:55 IST
**Session Recall:** `session_recall/2026-12-17_17-54-55/`
**Directive:** Prioritize hands-on exploration of Microsoft Foundry's **Browser Automation Tool (BAT)** via **Foundry Toolbox** over supporting AutoBrief app components (Cosmos UI, Functions, Logic Apps, ACS Email).

---

## Scenario Coverage Matrix (Days 3–5)

| Day | Focus Area | Researcher Scenarios Covered | Concrete Outputs |
|---|---|---|---|
| **Day 3** | **BAT-via-Toolbox Integration & Initial Workflow** | - Integrating BAT through Foundry Toolbox (`autobrief-browser`)<br>- Initial live browser automation workflow<br>- Session recordings & troubleshooting capabilities<br>- Hosted Agent rationale & BAT-via-Toolbox vs. Remote MCP | - Keyless Playwright connection + published `autobrief-browser` Toolbox v1<br>- Python BAT runner (`agent/`) using DeepInfra + Toolbox MCP (`https://ai.azure.com/.default`)<br>- Live run on Azure Updates (`https://azure.microsoft.com/en-us/updates/`) + Yahoo Finance bot probe<br>- Blob storage (`pwstrgrgautobriefstuad84`) & Foundry trace inspection |
| **Day 4** | **HITL Supervision, Multi-Step Flows & Bot Gates** | - Live View, Take Control & resumption of agent execution<br>- Complex, multi-step browser interactions (multi-filter chains, pagination, form state)<br>- Bot detection & website automation restrictions | - Controlled target form + multi-step portal workflow<br>- Documented Live View / Take Control intervention & resumption behavior<br>- Bot-detection matrix across public sites (Cloudflare, Yahoo, Hugging Face, GitHub) |
| **Day 5** | **Auth/MFA, Private Sites & Final Synthesis** | - Authentication & MFA (Key Vault server-side credential injection + Take Control MFA handoff)<br>- Private website access (Playwright Workspaces VNet injection / private networking evaluation)<br>- Final study synthesis | - Authenticated portal / MFA handoff experiment<br>- Private-network / VNet feasibility & latency findings<br>- Consolidated 5-day BAT capability, limitation & DX report |
