# Workato manifest (export package)

This is the Workato export for the whole Procure-to-Pay build, in **one package**. Import it into a Workato workspace from **Projects → Import**, or through Recipe Lifecycle Management.

| File | What it holds |
|---|---|
| `p2p-full-project-v3.zip` | Everything: recipes 021–191, the six API endpoints (PO status, PO search, create purchase request, search requests, JSON and XML invoices), the shared validation function `RF \| P2P \| PO checker`, the Event Streams topic, the decision model, data tables, the transformation map, the Ruby SDK vendor connector, the AI folder (Procurement Genie, skills, MCP server, knowledge base), and both Workflow Apps (Purchase Requests and Invoice Review) |

Older packages (v2 and the two separate app zips) were replaced by v3 and are still in the commit history.

## Before you import

- **No credentials are included.** Workato never exports passwords, tokens or keys. After import, sign in to each connection yourself: Salesforce, Oracle Database (through an on-prem agent), MuleSoft goods receipts (HTTP), Vendor Portal (custom connector), Workbot for Slack and RecipeOps.
- **Lookup table rows are not included.** Fill in `LKP | P2P Department Approvers` with your own departments and manager emails. The department check in the PO checker function reads this table, so a department without a row is rejected.
- The goods-receipt connection calls a public MuleSoft **mock** API that was used for testing.

## What changed in v3

- **084 Search requests:** find a purchase request by request ID, or by email (item only together with email), before it becomes a PO.
- **One set of rules, every door:** the API endpoint (083) and the Genie skill both call the same recipe function, which checks department, quantity, price and email format, then creates the request.
- **Genie requests now start Slack approval**, and pass the IT-purchase flag to the decision model.
- **One package:** every asset the recipes need now sits inside the project, so the export no longer depends on other packages.

Built as an independent project in a Workato trial workspace.
