# P2P Procurement Agent (Python + Gemini + Workato)

A chat agent that lets anyone in the company **look up, search and raise purchase requests in plain English**.
The agent's brain is Google Gemini; every real action goes through **Workato API endpoints**, which hold the business rules and connect to Oracle, the Purchase Requests Workflow App and Slack approvals.

> I built this step by step to learn how AI agents work under the hood (tools, loop, memory, interface, guardrails) before moving to an agent framework.

---

## What it can do

| Ask the agent… | What happens behind the scenes |
|---|---|
| "What's the status of PO-261213205711?" | `get_po_status` → `GET /po-status` → Oracle |
| "Show all Finance orders" / "any printer orders?" | `search_pos` → `GET /po-search` (department, item, PO filters, all optional) |
| "Raise a request for 3 webcams at 2,500 each for IT" | Agent shows a summary → you say yes → `create_purchase_request` → `POST /create-prs` → Workflow App → Slack approval |
| "What's happening with my monitor request?" | `get_request_status` → `GET /search-requests` → Purchase Requests data table (pending, approved or rejected, before it becomes a PO) |

There's also a **Chat with Genie** button that opens the Workato Genie, which uses the same rules (see the architecture below).

## Architecture

```
 Streamlit chat UI (app.py)
        │
 Gemini (gemini-3.5-flash-lite) ── picks a tool, fills the arguments
        │
 Python tools  ──  api-token header  ──►  Workato API Platform
                                           ├─ 081  GET  /po-status     → Oracle (on-prem agent)
                                           ├─ 082  GET  /po-search     → Oracle (optional filters)
                                           ├─ 084  GET  /search-requests → Purchase Requests table
                                           └─ 083  POST /create-prs ─┐
                                                                     ▼
 Workato Genie skill ───────────────────────► RF  P2P PO checker (recipe function)
                                               • department exists? (lookup table)
                                               • quantity ≥ 1, unit price > 0
                                               • email format check
                                               • creates the request in the Workflow App
                                                        │
                                               041  Slack approval to the department head
```

**One set of rules, two doors in.** The API endpoint (083) and the Genie skill both call the same recipe function, so a bad request is blocked the same way whichever door it uses.

## Guardrails (and why each one exists)

| Guardrail | Where | Why |
|---|---|---|
| Confirm before create (`confirmed: bool`) | Python code | The model ignored "ask first" in the description and created a request on its own. A code-level check can't be skipped. |
| Never guess a value; ask if anything is missing | Tool description | The model "assumed" ₹1,00,000 from "maximum 2 lakhs". |
| Use the email exactly as typed | Tool description | The model silently "fixed" `test@example` to `test@example.com`. |
| Email format, department, quantity, price checks | Workato recipe function | The server must validate even if the AI doesn't. Never trust the caller. |
| Polite tone, three-strikes close | System instruction + Python counter | The AI judges rudeness (it caught Hindi and `sh*t`); Python does the counting, because AI shouldn't be trusted to count. |
| Search a request by ID, or by email; item only together with email | Workato 084 | Nobody can list other people's requests by searching an item name. Missing input gets a 400 that says what to send; nothing found gets a 404. |
| Fallback reply | Python | If the model returns nothing, the user gets a hint instead of `None`. |
| Secrets in `.env` only | `.gitignore` | Keys and workspace URLs never reach GitHub. |

## Files

| File | What it is |
|---|---|
| `app.py` | The Streamlit agent: 4 tools, chat memory, guardrails, branded dark UI |
| `.streamlit/config.toml` | Dark theme with a neon green accent |
| `agent.py` | First version: one tool, one question, in the terminal |
| `test_workato.py` | Plain `requests` call to test an endpoint without the AI |
| `hello.py` | First Gemini call, to check the key works |
| `.env.example` | The settings you need (copy it to `.env`) |
| `requirements.txt` | Python packages |

## Run it

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env      # then fill in your own values
streamlit run app.py
```

Note: the Gemini free tier may use prompts to improve its models, so only use test data.

---

## Error log (problem → cause → fix)

| # | Problem | Cause | Fix |
|---|---|---|---|
| 1 | `python` not recognised | Python not installed / not on PATH | Installed Python with "Add to PATH" ticked |
| 2 | `Activate.ps1` blocked | PowerShell execution policy | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| 3 | `No module named google` | SDK not installed in the venv | `pip install google-genai` |
| 4 | 404: model no longer available | `gemini-2.5-flash` retired for new users | Switched to `gemini-3.5-flash-lite` |
| 5 | ValueError, invalid model name | A space instead of a dash in the name | Fixed the typo |
| 6 | Agent couldn't say who approved a PO | Endpoint didn't return that field | Added `approved_by` to the 081 response |
| 7 | Postman 401 while Python worked | Old Postman request held a stale key | Made a fresh request; API logs showed the client blank |
| 8 | `ORA-00904 "FINANCE" invalid identifier` | Data pill not in quotes in the WHERE clause | Wrapped pills in single quotes |
| 9 | Search returned 0 rows for "finance" | Case mismatch | `UPPER()` on both sides |
| 10 | `ORA-00907 missing right parenthesis` | Typed placeholder text instead of a pill; missing OR | Rebuilt the condition with real pills |
| 11 | Amounts shown in dollars | Model assumed USD | "All amounts are in INR" in every docstring |
| 12 | 500 "User does not exist" on create | Workflow App "Created by" needs a real portal user | Left it empty (service-identity pattern); requester email holds the person |
| 13 | Red lines in `app.py` | Function pasted inside an `if` block | Moved it to the top level (indentation is structure in Python) |
| 14 | Request created without asking | Description alone isn't a guarantee | Added the `confirmed` code guard |
| 15 | Keyboards marked "not IT" | No rule for the model | Docstring rule; summary always shows the IT flag |
| 16 | Agent replied `None` | No item search; empty model reply | Added item/PO filters to 082 and a fallback message |
| 17 | 503 and Oracle "connection lost" | On-prem agent services were stopped | Started the services; re-entered the DB password (ORA-01005) |
| 18 | Slack job failed for "Labour" | No approver row for that department | Department lookup check in the create flow |
| 19 | Agent added `.com` to an email | Model being "too helpful" | "Use the email exactly as typed" + server-side format check |
| 20 | Agent guessed a price | Vague input ("maximum 2 lakhs") | "Never guess any value; ask" rule |
| 21 | Genie requests never reached Slack | Skill wrote straight to the data table, so the app trigger never fired | Skill now calls the shared recipe function, which uses the Workflow App |
| 22 | Recipe function: input evaluation error | Amount formula multiplied the item name | Changed it to quantity × unit price |
| 23 | 083 returned 200 with an empty message | Function sends a message only on failure | 083 builds its own success message with the record ID |
| 24 | Agent said "not found" for a pending request | Search only looked in Oracle; requests reach Oracle only after approval | New endpoint 084 searches the Purchase Requests table |
| 25 | 084 response repeated the message in every row | Fields were flat inside an array | Object with one `message` and a `requests` array of objects |
| 26 | Postman "Access to this API is disallowed" | Old Postman request kept stale settings | Fresh Postman request |
| 27 | Agent still used the PO tool for a request ID | New function not added to the `tools` list | Registered `get_request_status` and restarted Streamlit |
| 28 | Dark theme not applied | File named `config.tonal` | Renamed to `config.toml` inside `.streamlit` |

## What's next

- Move to an agent framework (Google ADK) and compare
