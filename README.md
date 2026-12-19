# Procure-to-Pay (P2P) Automation with Agentic AI on Workato

![Procure-to-Pay on Workato, built end to end](assets/slides/01-cover.svg)

![Workato](https://img.shields.io/badge/Workato-iPaaS-6366F1?style=flat-square) ![Agent Studio](https://img.shields.io/badge/Agent%20Studio-Genies%20%7C%20Skills-22D3EE?style=flat-square) ![MCP](https://img.shields.io/badge/MCP-Server-0EA5E9?style=flat-square) ![Event Streams](https://img.shields.io/badge/Event%20Streams-pub%2Fsub-818CF8?style=flat-square) ![Oracle](https://img.shields.io/badge/Oracle-Database-F80000?style=flat-square) ![MuleSoft](https://img.shields.io/badge/MuleSoft-Anypoint-00A0DF?style=flat-square) ![Status](https://img.shields.io/badge/Status-20%2F20%20modules%20tested-34D399?style=flat-square) ![Manifest](https://img.shields.io/badge/Importable-Workato%20manifest%20v3-F59E0B?style=flat-square)

An independent, end-to-end Procure-to-Pay build on Workato. It takes an employee's purchase request through rules-based approval, a purchase order in an Oracle ERP simulation, a vendor invoice through an API, and a **three-way match** of invoice, order and goods receipt. Invoices that don't match go to a **review queue**, where a reviewer approves or rejects them with a note. A **Procurement Genie** and a **Workato MCP Server** let people and external AI clients use the same governed recipes.

| | |
|---|---|
| **Author** | Dinesh Garikipati |
| **Built** | December 2026, independent implementation |
| **Status** | All 20 modules (M0–M19) built and tested in a Workato trial workspace. The package was exported and imported into a second workspace as a stand-in TEST environment. **Not deployed to production.** |
| **Scenario** | Kaveri Components, a simulated manufacturer (amounts in INR) |

> **Scope note.** This is a self-directed portfolio project, not a client or production implementation.
> - **ERP:** Oracle Database Free (FREEPDB1) tables designed for this project, reached through the Workato On-Prem Agent. Not Oracle Fusion Cloud.
> - **Vendor system:** a practice HTTP API behind a custom Ruby SDK connector.
> - **Goods receipts:** a MuleSoft API designed in Anypoint Design Center and served by the MuleSoft **mocking service**. It returns the same sample receipt for every purchase order.
> - **Payment:** the flow ends at a matched or reviewed invoice. No payment run or banking integration.

> [!TIP]
> **Don't just read it, import it.** The whole build ships as one ready-to-import Workato package, [`p2p-full-project-v3.zip`](manifests/p2p-full-project-v3.zip): recipes, 6 API endpoints, Event Streams, Ruby SDK connector, decision model, the shared validation function, Genie, skills, MCP server, and both Workflow Apps. See [Try it yourself](#13-try-it-yourself).

> [!NOTE]
> **New: a Python AI agent on top of this build.** [`python-ai-agent/`](python-ai-agent/) is a chat agent (Gemini + Streamlit) that searches purchase orders, checks pending requests and raises new ones through four Workato API endpoints, with a confirm-before-create guard, server-side validation and a full error log.

---

## Contents

1. [Business problem](#1-business-problem)
2. [Process coverage](#2-process-coverage)
3. [Architecture](#3-architecture)
4. [Agentic AI](#4-agentic-ai)
5. [API endpoints](#5-api-endpoints)
6. [Modules](#6-modules)
7. [Security and error handling](#7-security-and-error-handling)
8. [Verified test results](#8-verified-test-results)
9. [Problems found and fixed](#9-problems-found-and-fixed)
10. [Known gaps](#10-known-gaps)
11. [Setup prerequisites](#11-setup-prerequisites)
12. [Repository structure](#12-repository-structure)
13. [Try it yourself](#13-try-it-yourself)

---

## 1. Business problem

Purchase requests arrive by email, approvals get lost, vendors send invoices that finance re-types, and nobody can say whether the goods actually arrived before an invoice is paid.

This build replaces that with one governed path, from "I need to buy this" to "this invoice matches the order and the receipt":

- Approval rules live in a Decision Model, not in recipe logic.
- The real approver is checked: a Slack click is matched against an approvers table.
- Approved purchase orders reach the ERP and an audit log through one event.
- Vendors submit invoices through an API, in JSON or XML.
- An invoice passes only when invoice, order and goods receipt agree. Everything else goes to a reviewer.

## 2. Process coverage

| # | Step | How it is automated |
|---|---|---|
| 1 | Request | Workflow Apps form, or the Raise Purchase Request Skill through the Genie (after an explicit "yes") |
| 2 | Routing | Decision Model on amount, department and IT flag: six rules and a safe default |
| 3 | Approval | Workflow Apps stages and Slack Workbot buttons; the clicker's email is checked against the approvers table |
| 4 | PO distribution | One message on the `PO Approved` Event Stream topic; two subscribers (audit log, Oracle ERP) |
| 5 | ERP sync | Oracle upsert through the On-Prem Agent, unique key `PO_NUMBER` |
| 6 | Vendor PO | Custom Ruby SDK connector, called from the approval recipe before the event is published |
| 7 | Invoice in | `POST /invoices` (JSON) and `POST /invoices-xml` (XML) on the Workato API Platform |
| 8 | Goods receipt | `GET /goods-receipts?po_number=` on the MuleSoft API, through the HTTP connector |
| 9 | Three-way match | Invoice amount = Oracle order amount = received amount |
| 10 | Duplicates | Invoice number checked in a Data Table before any write → `409` |
| 11 | Exceptions | Data Table row, a warning in Workato Logs, and a row in the review queue |
| 12 | Review | Workflow App page: reviewer picks an invoice, adds a note, approves or rejects |
| 13 | Reporting | Nightly export of all purchase orders to a dated CSV in Workato File Storage |
| 14 | Assistant | Procurement Genie with recipe-based Skills; MCP Server for external AI clients |
| 15 | Monitoring | Dashboard, Logs, and a Slack alert with a job link for every failed job |

## 3. Architecture

![Architecture: channels, Workato, systems](assets/slides/02-architecture.svg)

<details><summary><b>Mermaid version</b></summary>

```mermaid
flowchart LR
  subgraph SRC["Channels"]
    EMP["Employees<br/>Workflow Apps portal"]
    MGR["Approvers<br/>Slack Workbot / portal"]
    VEN["Vendors<br/>Workato API Platform"]
    AI["AI users and clients<br/>Procurement Genie / MCP"]
    REV["AP reviewer<br/>Invoice Review app"]
  end

  subgraph ORCH["Workato"]
    DM["Approval routing<br/>Decision Model"]
    PUB["Approval recipe<br/>calls vendor connector, then publishes"]
    TOPIC{{"Event Stream<br/>PO Approved"}}
    S1["Subscriber: ERP upsert"]
    S3["Subscriber: audit log"]
    INV["Invoice recipes (JSON, XML)<br/>fields, duplicates, three-way match"]
    RQ["Review recipes<br/>load queue, approve / reject"]
    EXP["Nightly PO export"]
  end

  subgraph DST["Systems"]
    ORA[("Oracle Database Free<br/>via On-Prem Agent")]
    VSYS["Vendor system<br/>Ruby SDK connector"]
    DT[("Workato Data Tables<br/>invoices, exceptions")]
    MULE["MuleSoft API (mock)<br/>goods receipts"]
    FS[("File Storage<br/>dated CSV")]
  end

  EMP --> DM
  MGR --> DM
  DM --> PUB
  PUB --> VSYS
  PUB --> TOPIC
  TOPIC --> S1 --> ORA
  TOPIC --> S3
  VEN --> INV
  INV --> ORA
  INV --> MULE
  INV --> DT
  REV --> RQ --> DT
  AI --> DM
  EXP --> ORA
  EXP --> FS
```

</details>

### Event Streams vs callable recipe functions

| Use | When | In this project |
|---|---|---|
| **Event Streams** | Several consumers need the same fact, no reply is needed, each must fail on its own | `PO Approved` → Oracle ERP, audit log |
| **Recipe function / Skill** | One caller needs an answer back right away | Approval-route and request-status lookups |

### Three-way match

![Only invoices that match the order and the receipt pass](assets/slides/03-three-way-match.svg)

```mermaid
flowchart LR
  A["Vendor POSTs invoice<br/>JSON or XML"] --> B{"Required fields?"}
  B -- no --> E400["400"]
  B -- yes --> C["Oracle: select PO"]
  C --> D{"Duplicate invoice?"}
  D -- yes --> E409["409"]
  D -- no --> F{"PO found?"}
  F -- no --> E404["404"]
  F -- yes --> G["MuleSoft: GET goods receipt"]
  G --> H{"invoice = order<br/>AND received = order?"}
  H -- yes --> M["Matched · 200"]
  H -- no --> X["Exception · 200<br/>Data Table + log + review queue"]
```

## 4. Agentic AI

![An AI agent that acts through governed recipes](assets/slides/04-agentic-ai.svg)

| Component | Role | In this project |
|---|---|---|
| **Procurement Genie** | AI agent built in Agent Studio | Job description sets responsibilities and refusals |
| **Skills** (recipes) | Governed actions the Genie can run | Get Approval Route, Get Request Status, Raise Purchase Request |
| **MCP Server** | Exposes Skills to external AI clients as tools | `SKL_P2P_Get_Request_Status`, `SKL_P2P_Get_Approval_Route`, both read-only |
| **Knowledge Base** | Would ground policy answers | **Not working on the trial:** uploaded documents were accepted but never stored |

**Guardrails**
- The Genie never runs **Raise Purchase Request** without an explicit "yes". It was added after the Genie created a request without asking during testing.
- The Skill recipe validates input itself, so the model cannot skip validation.
- Requests outside procurement are refused.

```mermaid
sequenceDiagram
  participant C as External AI client
  participant M as Workato MCP Server
  participant R as Skill recipe
  participant S as Decision Model / Data Table

  C->>M: list tools
  M-->>C: Get Request Status, Get Approval Route
  C->>M: call Get Approval Route {amount, department, is_it_purchase}
  M->>R: run recipe
  R->>S: evaluate
  S-->>R: result
  R-->>M: output
  M-->>C: {approval_level, it_head_required, finance_informed}
```

Live call from an external AI client (test data):

```json
// Get Approval Route {"amount": 250000, "department": "Engineering", "is_it_purchase": "Yes"}
{"approval_level": "Manager and Director", "it_head_required": "Yes", "finance_informed": "No"}
```

## 5. API endpoints

### Workato API Platform (vendor-facing)

One API client per vendor (`VENDOR | Acme Supplies`), key sent in the `api-token` header. Policy: 60 calls a minute, 30,000 per 30 days.

| Method | Path | Purpose | Responses |
|---|---|---|---|
| GET | `/po-status?po_number=` | Vendor reads a purchase order's status | 200 · 401 no key · 404 unknown PO |
| POST | `/invoices` | Submit an invoice as JSON | 200 Matched / Exception · 404 unknown PO · 409 duplicate |
| POST | `/invoices-xml` | Submit an invoice as XML | 200 Matched / Exception · 400 missing field · 404 · 409 |

### MuleSoft (Anypoint Platform)

| Method | Path | Contract |
|---|---|---|
| GET | `/goods-receipts?po_number=` | RAML 1.0, designed in Design Center. `po_number` is required, a string, pattern `^PO-[0-9]+$`. Returns `receipt_number`, `po_number`, `received_amount`, `received_date`. |

Workato calls it through the HTTP connector (`CON | P2P | MuleSoft Goods Receipts`). The mock is public and returns sample data only; a production API would use client ID and secret enforcement in API Manager.

## 6. Modules

![A review queue, a support role, a cost view](assets/slides/05-review-governance.svg)

| Module | What was built | Test |
|---|---|---|
| M0 | Setup, Oracle reached through the On-Prem Agent | Tables queried through the agent |
| M1 | Data tables, lookup tables, naming conventions | Test recipe reads each table |
| M2 | Ruby SDK vendor connector (action + polling trigger) | Connection test, create PO, trigger test |
| M3 | Custom OAuth profile on a Salesforce External Client App | Connected; SOQL returned accounts |
| M4 | Request and approval Workflow App | Request created and approved in the portal |
| M5 | Slack Workbot approvals with approver check | Only a listed approver can approve |
| M6 | Event Streams: one topic, two subscribers | One approval → audit log job and ERP job |
| M7 | Oracle upsert through the On-Prem Agent | Repeated job updated the row, no duplicate |
| M8 | Vendor API on the API Platform | Postman 200, 401, 404 |
| M9 | Invoice matching, JSON and XML | Matched, Exception, 400, 404, 409 |
| M10 | Nightly PO export to CSV | Dated file with all rows |
| M11 | Logs, dashboard, Slack failure alert | Alert posted with a working job link |
| M12 | Export and import of the project package | Imported into a second workspace; smoke test passed |
| M13 | Decision Model for approval routing | Six rules and a default return the right level |
| M14 | Transformation map (vendor invoice → invoice record) | Test recipe returned the mapped record |
| M15 | Invoice Review app: queue, approve, reject | Reviewer approved and rejected; rows left the queue |
| M16 | Procurement Genie with Skills | Live answers, confirm-before-create, refusal |
| M17 | MCP Server with two read-only tools | External AI client called both tools |
| M18 | Custom support role; usage review | Role saved; usage read by type and by recipe |
| M19 | MuleSoft goods-receipt API; three-way match | Mismatch caught by the receipt alone, in JSON and XML |

## 7. Security and error handling

**Security**
- **Least privilege:** the Oracle service user has SELECT, INSERT and UPDATE on the P2P table only, in a schema with no login. A custom project role lets support see recipes, job history and connections without editing, starting or stopping anything.
- **Own OAuth app** for Salesforce, revocable from Salesforce.
- **Real approver:** a Slack click is checked against the approvers table.
- **Review queue:** reviewers act through the app page, never on the raw data table.
- **No secrets** in this repository, in exports or in logs. Credentials live only in Workato connections.

**Reliability**

| Mechanism | Implementation |
|---|---|
| Validate before write | Required-field check before any lookup or write (XML → 400) |
| Idempotency | Upsert on `PO_NUMBER`; duplicate invoice → 409 |
| Failure vs mismatch | A MuleSoft error fails the job and alerts Slack; it is never recorded as a mismatch |
| Isolation | Each Event Stream subscriber runs and fails on its own |
| Traceability | PO and invoice numbers in every log line and alert |
| Configuration | Approval rules in a Decision Model, approvers in a lookup table |

## 8. Verified test results

![What was tested and verified](assets/slides/06-verified-results.svg)

All results were observed in the Workato trial workspace, except the smoke test, which ran in the second workspace.

| Area | Result |
|---|---|
| Event Streams | One approval → one message → audit log job and Oracle ERP job |
| Idempotency | A repeated ERP job updated the Oracle row; a re-sent invoice got 409 |
| Vendor API | Postman returned 200, 401 and 404 for PO status |
| Invoices | Equal amounts → Matched; wrong amount → Exception; missing XML field → 400; unknown PO → 404 |
| Three-way match | Order 3200, invoice 3200, receipt 2500 → Exception, in both JSON (INV-1008) and XML (INV-2012) |
| Review page | Reviewer approved INV-1005 and rejected INV-2010 from the live app; both left the queue |
| Monitoring | A failed job posted a Slack alert with a working job link |
| MCP | An external AI client called Get Approval Route and got the live result |
| Deployment | Package imported into a second workspace; vendor connection re-authorised; smoke test passed |

## 9. Problems found and fixed

![Real problems, real fixes](assets/slides/07-problems-solved.svg)

38 problems were logged during the build. A selection:

| Problem | Cause | Fix |
|---|---|---|
| Decision Model failed: "node has no outgoing edges" | A second rule table sat on the canvas, off the path | One table: six rules and a safe default |
| Every form request went to Manual review | The checkbox stores true/false; the rules expected Yes/No | Translated the value in the recipe |
| Anyone in the Slack channel could approve | A click gives only a Slack user ID | Looked up the email and compared it with the approvers table |
| Salesforce login: `redirect_uri_mismatch` | Workato sends `www.workato.com/oauth/callback`, not the address entered | Added the address Workato actually sends; waited for Salesforce to apply it |
| On-prem agent stayed "Awaiting setup" | Its Windows service was not started; the old agent's was | Stopped the old service, started the new one |
| Oracle upsert: "Unique key not defined" | The step did not know which column identifies a row | Set `PO_NUMBER` as the unique key |
| Equal XML amounts came out as Exception | Compared a list pill and text, not two numbers | Used the `content` pill, with `.to_f` on both sides |
| Review page table would not take the rows | Columns are declared on the recipe trigger, not the page | Added the table schema to the trigger |
| HTTP step: "only requests with base URL are allowed" | The path started with `/` and dropped the base URL | Full address starting with the base URL |
| Exception note blamed the invoice when the receipt differed | The note was written for a two-way match | New note: the three amounts do not all agree |

## 10. Known gaps

- The goods-receipt API is a MuleSoft **mock**: it returns the same receipt (2500 received) for every PO.
- Malformed XML returns **500**, not 400. It needs an error handler around Parse XML.
- The vendor call sits inside the approval recipe; it should become a third Event Stream subscriber.
- An approver without a Slack account makes the approval job fail.
- The Knowledge Base holds no documents on the trial workspace.
- The support role is not yet assigned to a user.
- The transformation map is tested but not yet used by a live endpoint.
- The nightly export is a full export, not incremental.

## 11. Setup prerequisites

| Requirement | Purpose |
|---|---|
| Workato workspace with API Platform, Event Streams, Workflow Apps, Workbot, Agent Studio and MCP Servers | Build |
| Workato On-Prem Agent on a machine that can reach Oracle | Hybrid connectivity |
| Oracle Database Free (FREEPDB1) | ERP simulation |
| Slack workspace (admin) | Workbot approvals |
| Salesforce Developer org | External Client App for the custom OAuth profile |
| MuleSoft Anypoint Platform account | Goods-receipt API (Design Center + mocking service) |
| Postman | API testing |

## 12. Repository structure

```
workato-procure-to-pay-agentic-ai/
├── README.md        # architecture, flows, API contracts, results, problems, gaps
├── assets/slides/   # 7 infographic slides (SVG) used in this README
├── manifests/       # 3 importable Workato packages + import guide
├── python-ai-agent/ # Gemini + Streamlit chat agent that calls the Workato APIs
└── .gitignore
```

Postman collections are not published here. They are available for walkthroughs on request.

Naming conventions: `REC | P2Pnnn | Purpose` · `CON | System | Purpose` · `DT | P2P | Name` · `TOPIC | P2P | Name` · `APP | P2P | Name` · endpoints are lower case.

## 13. Try it yourself

Everything in this README is in [`manifests/`](manifests/) as Workato export packages. Import them and open the same recipes, apps and AI assets that were tested above.

| Package | What you get |
|---|---|
| [`p2p-full-project-v3.zip`](manifests/p2p-full-project-v3.zip) **(latest, everything in one package)** | Everything below plus: endpoints `/po-search`, `/create-prs`, `/search-requests` (082–084), the shared validation recipe function `RF \| P2P \| PO checker`, the decision model, data tables, and both Workflow Apps |
| [`p2p-full-project-v2.zip`](manifests/p2p-full-project-v2.zip) (older) | The core project: the PO, ERP, audit, vendor, invoice and three-way-match recipes; 3 API endpoints (JSON invoice, XML invoice, PO status); the `PO Approved` Event Streams topic; the transformation map; the **Ruby SDK** vendor connector; the alert recipe; and the AI folder (**Procurement Genie**, 3 skills, **MCP server**, knowledge base) |
| [`app-purchase-requests.zip`](manifests/app-purchase-requests.zip) | The **Purchase Requests** Workflow App: the request form and approval pages, recipe 041, the **Approval Routing decision model** and the department approvers lookup table |
| [`app-invoice-review.zip`](manifests/app-invoice-review.zip) | The **Invoice Review** Workflow App: the exceptions review queue page, the exceptions data table, and recipes 151 and 152 |

**How to import**

1. In Workato, go to **Projects → Import** (or **Recipe Lifecycle Management → Import**) and upload a zip. Use `p2p-full-project-v3.zip`; it holds everything.
2. Sign in to each connection. Workato never exports credentials, so the packages contain none.
3. Fill in the `LKP | P2P Department Approvers` lookup table with your own departments and approvers.
4. Start the recipes, then follow the [verified test results](#8-verified-test-results) to check them.

Every package was scanned before publishing: no passwords, keys, tokens, email addresses or workspace hostnames. The [import guide](manifests/README.md) lists each connection and what it needs.

---

Author: Dinesh Garikipati · [LinkedIn](https://www.linkedin.com/in/dgttt) · [GitHub](https://github.com/DineshGarikipati)
