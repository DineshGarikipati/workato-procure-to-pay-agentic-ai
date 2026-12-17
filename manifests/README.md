# Workato manifests (export packages)

These are the Workato project exports for this Procure-to-Pay build. You can import each zip into a Workato workspace from **Projects → Import**, or through Recipe Lifecycle Management.

| File | What it holds |
|---|---|
| `p2p-full-project-v2.zip` | The main P2P project: recipes 021–191, API endpoints (JSON and XML invoices, PO status), the Event Streams topic, the transformation map, the Ruby SDK vendor connector, and the AI folder (Procurement Genie, skills, MCP server, knowledge base) |
| `app-purchase-requests.zip` | The Workflow App for purchase requests: the request form and approve pages, the requests table, recipe 041, the Approval Routing decision model and the department approvers lookup table |
| `app-invoice-review.zip` | The Workflow App for invoice exceptions: the review queue page, the exceptions table, and recipes 151 and 152 |

## Before you import

- **No credentials are included.** Workato never exports passwords, tokens or keys. After import, sign in to each connection yourself: Salesforce, Oracle Database (through an on-prem agent), MuleSoft goods receipts (HTTP), Vendor Portal (custom connector), Workbot for Slack and RecipeOps.
- **Lookup table rows are not included.** Fill in `LKP | P2P Department Approvers` with your own departments and manager emails.
- The goods-receipt connection calls a public MuleSoft **mock** API that was used for testing.
- The `DM | P2P | Approval Routing` decision model is in the Purchase Requests app package. Recipe 041 uses it, and a manifest can only include assets that sit inside its own project.

Built as an independent project in a Workato trial workspace.
