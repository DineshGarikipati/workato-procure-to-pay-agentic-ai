# Procure-to-Pay (P2P) Automation Platform with Agentic AI on Workato

![Procure-to-Pay on Workato: integration, automation and AI agents in one governed architecture](assets/slides/01-cover.svg)

![Workato](https://img.shields.io/badge/Workato-iPaaS-6366F1?style=flat-square) ![Agent Studio](https://img.shields.io/badge/Agent%20Studio-Genies%20%7C%20Skills%20%7C%20KB-22D3EE?style=flat-square) ![MCP](https://img.shields.io/badge/MCP-Server-0EA5E9?style=flat-square) ![Event Streams](https://img.shields.io/badge/Event%20Streams-pub%2Fsub-818CF8?style=flat-square) ![Oracle](https://img.shields.io/badge/Oracle-Database-F80000?style=flat-square) ![MuleSoft](https://img.shields.io/badge/MuleSoft-CloudHub-00A0DF?style=flat-square) ![Status](https://img.shields.io/badge/Status-DEV%20%E2%86%92%20TEST-34D399?style=flat-square)

An independent, end-to-end Procure-to-Pay implementation on Workato. It takes an employee's purchase request through approval, purchase order, vendor invoice and **three-way invoice matching** to **ready for payment**. The **Procurement Genie** and a **Workato MCP Server** let people and external AI clients use the same governed recipes.

| | |
|---|---|
| **Author** | Dinesh Garikipati, Workato Integration Lead |
| **Built** | December 2026, independent implementation |
| **Status** | All 20 modules (M0–M19) built and acceptance-tested in Workato **DEV**; promoted to **TEST** with Recipe Lifecycle Management. **Not deployed to production.** |
| **Scenario** | Kaveri Components, a simulated manufacturer (amounts in INR) |

> **Scope note.** This is a self-directed portfolio project, not a client or commercial production implementation.
> - **Oracle Database ERP simulation:** Oracle Database (FREEPDB1) tables designed for this project. This is *not* Oracle Fusion Cloud.
> - **Vendor system:** a mock REST API.
> - **Goods receipts:** a small MuleSoft API on CloudHub serving a sample data set.
> - **Payment:** matched invoices are marked *ready for payment*. No payment run or banking integration is included.

---

## Contents

1. [Business problem](#1-business-problem)
2. [Business process coverage](#2-business-process-coverage)
3. [Architecture](#3-architecture)
4. [Agentic AI architecture](#4-agentic-ai-architecture)
5. [API endpoints](#5-api-endpoints)
6. [Module-wise feature coverage](#6-module-wise-feature-coverage)
7. [Security and error handling](#7-security-and-error-handling)
8. [Verified test results](#8-verified-test-results)
9. [Setup prerequisites](#9-setup-prerequisites)
10. [Deployment instructions](#10-deployment-instructions)
11. [Repository structure](#11-repository-structure)
12. [Evidence](#12-evidence)

---

## 1. Business problem

Purchase requests arrive by email, approvals get lost, vendors email PDF invoices, and finance re-types them into the ERP. Nobody can tell where a request is or who approved it.

The platform replaces this with one governed path, from *"I need to buy this"* to *"this invoice is ready to pay"*:

- Approvals are tracked and attributed to the real approver.
- Purchase orders flow to the ERP and vendor automatically.
- Vendors use an API instead of email.
- Only invoices that match the order and the receipt move to payment.
- Every transaction is traceable by a single correlation ID.

## 2. Business process coverage

| # | Process step | How it is automated |
|---|---|---|
| 1 | Purchase request creation | Workflow Apps form, or the **Raise Purchase Request** Skill via the Procurement Genie (after explicit confirmation) |
| 2 | Approval routing | Decision Model on amount, department and IT-purchase flag → approval level, IT-head requirement, finance notification |
| 3 | Multi-level approval | Workflow Apps approval stages and Slack **Workbot** buttons; runtime user connections record the real approver |
| 4 | PO generation and distribution | One `p2p.po.approved` Event Stream message → three independent subscriber recipes |
| 5 | ERP PO synchronization | Upsert into the Oracle Database ERP simulation through an On-Prem Group, keyed on PO number |
| 6 | Vendor PO distribution | Custom Connector SDK connector + Transformation Map |
| 7 | Vendor invoice submission | `POST /invoices` on the Workato API Platform (XML) |
| 8 | Goods receipt retrieval | MuleSoft CloudHub API `GET /goods-receipts?po={orderNumber}` via the HTTP Connector |
| 9 | Three-way invoice matching | Invoice vs PO vs goods receipt after XSD validation and XSLT transformation |
| 10 | Duplicate invoice prevention | Business key: vendor + invoice number |
| 11 | AP exception handling | Exceptions Data Table, Zendesk ticket, Workflow App exceptions page (override / return to vendor) |
| 12 | Invoice ready for payment | Status set on a successful match or an approved override |
| 13 | Procurement reporting | Nightly incremental Data Orchestration load → reporting table → Insights |
| 14 | Conversational procurement assistance | Procurement Genie (Knowledge Base + Skills) |
| 15 | End-to-end monitoring | Correlation-ID logging standard, Workato Logs, Insights dashboards |

## 3. Architecture

Every channel enters one Workato orchestration layer. The `p2p.po.approved` Event Stream topic decouples the destinations from each other.

![Architecture: sources, Workato orchestration, destinations](assets/slides/02-architecture.svg)

<details><summary><b>Mermaid version of the architecture</b></summary>


```mermaid
flowchart LR
  subgraph SRC["Source layer: channels"]
    EMP["Employees<br/>Workflow Apps portal"]
    MGR["Approving managers<br/>Slack Workbot / portal"]
    VEN["Vendors<br/>Workato API Platform"]
    AI["AI users and clients<br/>Procurement Genie / MCP"]
  end

  subgraph ORCH["Orchestration layer: Workato"]
    DM["Approval routing<br/>Decision Model + Lookup Tables"]
    PUB["Publisher recipe"]
    TOPIC{{"Event Stream topic<br/>p2p.po.approved"}}
    S1["Subscriber: ERP upsert"]
    S2["Subscriber: send to vendor"]
    S3["Subscriber: audit"]
    INV["Invoice processing<br/>XSD, XSLT, File Management<br/>three-way invoice matching"]
    DO["Data Orchestration<br/>nightly incremental load"]
  end

  subgraph DST["Destination layer: systems and services"]
    ORA[("Oracle Database ERP simulation<br/>FREEPDB1 via On-Prem Group")]
    VSYS["Mock vendor system<br/>Connector SDK + Transformation Map"]
    DT[("Workato Data Tables<br/>requests, audit, exceptions")]
    MULE["MuleSoft CloudHub<br/>goods-receipt API"]
    ZD["Zendesk<br/>AP exception tickets"]
    RPT[("Reporting table<br/>Insights dashboards")]
  end

  EMP --> DM
  MGR --> DM
  DM --> PUB --> TOPIC
  TOPIC --> S1 --> ORA
  TOPIC --> S2 --> VSYS
  TOPIC --> S3 --> DT
  VEN --> INV
  INV --> ORA
  INV --> MULE
  INV -->|mismatch| ZD
  INV -->|mismatch| DT
  AI --> DM
  AI --> DT
  DO --> RPT
```

</details>

**Cross-cutting, in every layer:** the correlation-ID logging standard (Workato Logs), Insights, Environment Properties, a Custom OAuth Profile (Salesforce External Client App), runtime user connections, workspace roles and Recipe Lifecycle Management.

| Layer | Components | Workato features |
|---|---|---|
| Source | Request form, approval screen, Slack approvals, vendor API, Genie chat, MCP clients | Workflow Apps portal, Workbot, API Platform, Agent Studio, MCP Server |
| Orchestration | Approval rules, event publisher and subscribers, invoice matching, reporting load | Decision Models, Lookup Tables, Common Data Models, Event Streams, Message Templates, File Management, Resources, Data Orchestration |
| Destination | Oracle Database ERP simulation, mock vendor system, Data Tables, MuleSoft API, Zendesk, reporting table | On-Prem Groups, Connector SDK, Transformation Maps, HTTP Connector, Zendesk connector, Data Pipelines |

### Event-driven fan-out

![One approval, one event, three independent subscribers](assets/slides/03-event-streams.svg)

### Event Streams vs callable recipe functions

| Use | When | In this project |
|---|---|---|
| **Event Streams** (publish-subscribe) | Several consumers need the same fact and no reply is needed; consumers must fail and recover independently | `p2p.po.approved` → ERP, vendor, audit |
| **Callable recipe function** | One caller needs a result back synchronously | Approval-route lookup, PO status lookup |

## 4. Agentic AI architecture

![Procurement Genie, recipe-based Skills, Knowledge Base and MCP Server](assets/slides/04-agentic-ai.svg)

| Component | Role | In this project |
|---|---|---|
| **Procurement Genie** | AI agent built in Agent Studio | Job description defines responsibilities and refusals |
| **Knowledge Base** | Grounds policy answers | Two-page procurement policy |
| **Skills** (recipes) | Governed actions the Genie can run | **Get Purchase Order Status**, **Get Approval Route**, **Raise Purchase Request** |
| **MCP Server** | Exposes Skills to external AI clients as tools | **Get Request Status** (`SKL_P2P_Get_Request_Status`), **Get Approval Route** (`SKL_P2P_Get_Approval_Route`), both read-only |
| **Recipes** | The execution layer under all of the above | Validation, connections, logging, audit |

### Genie-to-Skill execution flow

```mermaid
sequenceDiagram
  actor U as Employee
  participant G as Procurement Genie
  participant KB as Knowledge Base
  participant SK as Skill recipe
  participant DM as Decision Model
  participant SYS as Data Table / Oracle

  U->>G: "Who approves a 2.5 lakh laptop for Engineering?"
  G->>SK: Get Approval Route(amount, department, is_it_purchase)
  SK->>DM: evaluate decision table
  DM-->>SK: approval_level, it_head_required, finance_informed
  SK-->>G: result
  G-->>U: answer from live rules

  U->>G: "What is the policy on single-vendor purchases?"
  G->>KB: retrieve policy passages
  KB-->>G: relevant sections
  G-->>U: grounded answer (or "I don't know")

  U->>G: "Raise a request for 3 monitors"
  G-->>U: summary of item, amount, department, vendor: confirm?
  U->>G: "Yes"
  G->>SK: Raise Purchase Request(...)
  SK->>SK: validate input, create correlation ID
  SK->>SYS: write request row
  SK-->>G: request ID
  G-->>U: "Created PR-xxxx"
```

**Guardrails.**
- The Genie never calls **Raise Purchase Request** without an explicit "yes".
- The Skill recipe validates input itself, so the model cannot bypass validation.
- Requests outside procurement are refused.

### MCP tool invocation flow

```mermaid
sequenceDiagram
  participant C as External AI client
  participant M as Workato MCP Server
  participant R as Skill recipe
  participant S as Data Table / Decision Model

  C->>M: connect (authorized user)
  C->>M: list tools
  M-->>C: Get Request Status, Get Approval Route (name, description, input schema)
  C->>M: call Get Approval Route {amount, department, is_it_purchase}
  M->>R: run recipe
  R->>S: evaluate
  S-->>R: result
  R-->>M: output
  M-->>C: {approval_level, it_head_required, finance_informed}
  Note over C,M: An unauthorized user is refused. The client never sees connections or credentials.
```

**MCP tool contracts**

| Tool | Inputs | Outputs |
|---|---|---|
| Get Request Status | `request_id` (e.g. `PR-1001`) | `status`, `item`, `amount`, `department`, `approver_email` |
| Get Approval Route | `amount` (INR), `department`, `is_it_purchase` (`Yes`/`No`) | `approval_level`, `it_head_required`, `finance_informed` |

Example (live call from an external AI client, test data):

```json
// Get Approval Route {"amount": 250000, "department": "Engineering", "is_it_purchase": "Yes"}
{"approval_level": "Manager and Director", "it_head_required": "Yes", "finance_informed": "No"}
```

## 5. API endpoints

### Workato API Platform (vendor-facing)

The collection has one **API client per vendor**, each with an access profile and a rate limit. A vendor can read only its own purchase orders.

| Method | Path | Purpose | Request | Responses |
|---|---|---|---|---|
| `GET` | `/purchase-orders/{id}` | Vendor reads its own PO | Path `id` = PO number | `200` PO JSON · `401` missing or invalid credentials · `404` unknown PO · another vendor's PO refused · `429` rate limit |
| `POST` | `/invoices` | Vendor submits an invoice | XML body validated against `invoice.xsd` | `200` accepted · `400` invalid or failed XSD · `401` · duplicate invoice rejected · `429` |

### Invoice processing and three-way matching

![Invoice flow from submission to ready for payment](assets/slides/05-invoice-matching.svg)

### MuleSoft Anypoint Platform (CloudHub)

| Method | Path | Auth | Purpose |
|---|---|---|---|
| `GET` | `/goods-receipts?po={orderNumber}` | Client ID / client secret enforcement | Received quantity for three-way invoice matching |

Workato calls this endpoint through the HTTP Connector. The base URL is an Environment Property and the credentials live in the connection. A timeout or 5xx is a **retryable** error, never a mismatch.

## 6. Module-wise feature coverage

![20 modules, each closed by written acceptance checks](assets/slides/06-module-coverage.svg)

| Module | Built | Workato features | Acceptance check (passed) |
|---|---|---|---|
| M0 | Setup and availability check | Projects, workspace | Feature list; three Oracle tables queried through the agent |
| M1 | Foundations | Common Data Models, Lookup Tables, Environment Properties | Test recipe reads every table and property; output matches the PO model |
| M2 | Vendor connector | Connector SDK (Ruby) | Connection test; both actions and trigger work; clear invalid-key error |
| M3 | Own OAuth app | Custom OAuth Profiles | Own app on consent screen; revoke → clear failure → reconnect; out-of-scope refused |
| M4 | Request and approval app | Workflow Apps portal, Data Tables | Requester sees only own requests; manager approves with comment |
| M5 | Slack approvals | Workbot, Message Templates, Runtime User Connections | Slack and portal update one record; audit names the real approver |
| M6 | Approved-order event | Event Streams | One message → three jobs; stopped subscriber recovers |
| M7 | ERP via agent group | On-Prem Groups | Re-sent event updates, never duplicates |
| M8 | Vendor API | API Platform | Postman 200/400/401/404; cross-vendor read blocked; burst rate-limited |
| M9 | Invoice files and matching | File Management, Resources | Match → ready for payment; mismatch → exception + Zendesk; duplicate rejected |
| M10 | Reporting load | Data Orchestration, Data Pipelines | Incremental second run; 10,000-row bulk load without per-row jobs; IST/UTC correct |
| M11 | Logs and dashboard | Logs, Insights | Request traced by correlation ID; dashboard reconciled by hand |
| M12 | Deploy to TEST | Recipe Lifecycle Management | Runs in TEST with no hand edits; five-step smoke test passed |
| M13 | Approval rules | Decision Models | Threshold change re-routes approvals with no recipe edit |
| M14 | Vendor format | Transformation Maps | No field formulas in the subscriber |
| M15 | Exceptions page | Workflow App Pages, Data Tables | Override and return buttons update the row |
| M16 | Procurement Genie | Agent Studio, Genies, Skills, Knowledge Bases | Policy answer; live PO status; out-of-scope refusal; confirm-before-create |
| M17 | MCP server | MCP Servers | External AI client lists and calls tools; unauthorized user refused |
| M18 | Admin and usage | Workspace roles, usage monitoring | Run-only user cannot edit; top task-consuming recipes identified |
| M19 | Goods receipts on MuleSoft | HTTP Connector (MuleSoft Anypoint, CloudHub) | Same receipt in Postman and Workato; no-secret call refused; outage retried |

## 7. Security and error handling

**Security**
- **Least privilege:** a dedicated Oracle user with grants on the P2P tables only, minimum Salesforce OAuth scopes, and per-vendor API access profiles.
- **Custom OAuth Profile:** the company's own Salesforce External Client App, which can be revoked from Salesforce.
- **Runtime user connections:** approvals act as the real approver.
- **Workspace roles:** a run-only collaborator can view jobs but cannot edit recipes.
- **No secrets in code or exports:** credentials live only in Workato connections. RLM manifests exclude them, and this repository contains none.
- **No personal or payment data in logs:** only IDs and reasons are logged.
- **MCP:** tools are read-only, and access is limited to authorized users.

**Error handling and reliability**

| Mechanism | Implementation |
|---|---|
| Validate before write | XSD and field checks; bad data never reaches Oracle or the vendor |
| Idempotency | Upsert on PO number; duplicate check on vendor + invoice number |
| Retryable vs non-retryable | Timeouts and 5xx (e.g. MuleSoft down) are retried; data errors go to the exceptions table with a reason |
| Subscriber isolation | Event Streams subscribers fail and recover independently |
| Correlation ID | Created once at submission; carried in the event, API calls and every log line |
| Configuration | URLs, emails and limits in Environment Properties and Lookup Tables; nothing environment-specific in recipes |
| Time | Stored in UTC, displayed in IST |

## 8. Verified test results

![What was tested and verified](assets/slides/07-verified-results.svg)

All results below were observed in Workato DEV, except the smoke test, which ran in TEST. Evidence for each is listed in [section 12](#12-evidence).

| Area | Result |
|---|---|
| Acceptance | All 20 modules passed their written acceptance checks |
| Vendor API | Postman returned `200`, `400`, `401`, `404`; cross-vendor read blocked; burst rejected by the rate limit |
| Event Streams | One approval → one message → three subscriber jobs; stopped subscriber caught up on restart |
| Idempotency | Re-sent event updated the Oracle row instead of inserting a duplicate |
| Invoices | Matching invoice → ready for payment; wrong amount → exception + Zendesk ticket; duplicate → rejected |
| MuleSoft | Same receipt via Postman and Workato; call without secret refused; outage handled as retryable |
| Data Orchestration | 10,000-row bulk load completed without per-row jobs; second run loaded only changed rows |
| OAuth | Revoked in Salesforce → clear failure → reconnected |
| Procurement Genie | Grounded policy answer; live PO status; out-of-scope refusal; no create without confirmation |
| MCP | External AI client discovered and invoked both tools; unauthorized user refused |
| Deployment | DEV → TEST by manifest with no hand edits; five-step smoke test passed |

## 9. Setup prerequisites

| Requirement | Purpose |
|---|---|
| Workato workspace with two environments (DEV, TEST) or two workspaces | Build and promotion |
| Feature access: API Platform, Event Streams, Workflow Apps, Workbot, File Management, Data Orchestration, Insights, Agent Studio, MCP Servers, Custom OAuth Profiles, On-Prem Groups | Some features depend on the plan; check first |
| Workato On-Prem Agent on a host that can reach Oracle | Hybrid connectivity |
| Oracle Database (e.g. Oracle Database Free, FREEPDB1) | ERP simulation |
| Slack workspace (admin) | Workbot approvals |
| Salesforce Developer org | External Client App for the Custom OAuth Profile |
| MuleSoft Anypoint Platform account with CloudHub | Goods-receipt API |
| Zendesk account | AP exception tickets |
| Postman | API testing |
| Ruby + Workato Connector SDK gem (`workato-connector-sdk`) | Local connector development |
| An MCP-capable AI client | Testing the MCP Server |

## 10. Deployment instructions

How the project is promoted between environments. Source exports are not in this repository (see section 11).

1. **Database.** Create a least-privilege Oracle user for the P2P schema, then create the purchase order, goods receipt and invoice tables.
2. **On-Prem Agent.** Install the agent, add it to an On-Prem Group, and create the Oracle connection against the group.
3. **MuleSoft.** Deploy the goods-receipt API to CloudHub and apply client ID enforcement. Note the base URL.
4. **Connector.** Push the vendor connector to the workspace with the Workato Connector SDK.
5. **Import.** Import the project package into the target environment with Recipe Lifecycle Management. The manifest carries **no connection credentials**.
6. **Environment Properties.** Set the target values: vendor API base URL, MuleSoft base URL, alert email, retry limit.
7. **Connections.** Authorize each connection in the target environment: Oracle (agent group), Salesforce (Custom OAuth Profile), Slack, Zendesk, HTTP (MuleSoft), vendor connector.
8. **API Platform.** Create one API client per vendor, then assign the access profile and rate limit.
9. **Agentic AI.** Load the procurement policy into the Knowledge Base, attach the Skills to the Procurement Genie, and configure the MCP Server with access for authorized users only.
10. **Start and smoke test.** Start the recipes, subscribers first, then run the five-step smoke test.

## 11. Repository structure

```
workato-procure-to-pay-agentic-ai/
├── README.md              # architecture, flows, API contracts, test results
├── assets/
│   └── slides/            # 7 infographic slides (SVG) used in this README
└── .gitignore
```

This repository documents the architecture, design decisions and verified results. Workato recipe exports, the connector source, SQL scripts and Postman collections are not published here. They are available for walkthroughs on request.

## 12. Evidence

Screenshot evidence held for each verified result, available on request. Planned additions to this repository, with emails, keys, tokens and hostnames redacted:

| # | Evidence | Planned file |
|---|---|---|
| 1 | Workflow App request form and requester view | `docs/evidence/01-workflow-app.png` |
| 2 | Slack Workbot approval message | `docs/evidence/02-workbot-approval.png` |
| 3 | Event Stream topic with three subscriber jobs | `docs/evidence/03-event-streams.png` |
| 4 | Stopped subscriber catching up | `docs/evidence/04-subscriber-recovery.png` |
| 5 | Postman: 200 / 400 / 401 / 404 and rate-limit rejection | `docs/evidence/05-postman-api.png` |
| 6 | Oracle upsert job (no duplicate on re-send) | `docs/evidence/06-oracle-upsert.png` |
| 7 | Invoice exception row and Zendesk ticket | `docs/evidence/07-invoice-exception.png` |
| 8 | MuleSoft CloudHub application | `docs/evidence/08-cloudhub.png` |
| 9 | 10,000-row Data Orchestration run | `docs/evidence/09-bulk-load.png` |
| 10 | Correlation-ID trace in Logs | `docs/evidence/10-logs-trace.png` |
| 11 | Insights dashboard | `docs/evidence/11-insights.png` |
| 12 | OAuth revoke failure and reconnect | `docs/evidence/12-oauth-revoke.png` |
| 13 | Procurement Genie conversation (policy, status, confirm-before-create, refusal) | `docs/evidence/13-genie.png` |
| 14 | External AI client calling the MCP tools | `docs/evidence/14-mcp-client.png` |
| 15 | Project running in TEST and smoke-test results | `docs/evidence/15-test-environment.png` |


---

**Naming conventions:** `REC | P2Pnnn | Purpose | Type` · `CON | System | ENV | Purpose` · `LKP | Name` · `DT | Name` · topic `p2p.<object>.<event>` · endpoints are plural and lower case.

**Author:** Dinesh Garikipati, Workato Integration Lead · [LinkedIn](https://www.linkedin.com/in/dgttt) · [GitHub](https://github.com/DineshGarikipati)
