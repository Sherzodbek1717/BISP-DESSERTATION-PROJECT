# Requirements traceability and evaluation

How each PID objective and requirement is met, where it is in the code, and the test evidence.
Status: **Met**, **Partly met**, or **In progress** (state of 28 December 2026).

## Objectives

| PID objective | Status | Evidence |
|---|---|---|
| Analyse dispatch methods, TMS products and load boards; identify the gap | Met | Chapters 2 and 3 of the report; the as-is and to-be process models in [design.md](design.md) |
| Primary research: survey of 40+ dispatchers and small fleet owners, plus interviews | In progress | Questionnaire and interview guide in [survey.md](survey.md); the results go into the report |
| Design interface, database and architecture (prototypes, ERD) | Partly met | [design.md](design.md): ERD drawn from the real models, architecture, use cases, processes, sequence diagram. Working screens (`docs/screenshots`) took the place of separate prototypes |
| Develop the TMS core (record loads, drivers, trucks; assign; track status) | Met | FR2–FR5, FR7 below |
| Develop the decision and profitability engine | Met | FR6 below; `engine/core.py`. The comparison with real decisions is planned for early 2027 |
| Develop the analytics dashboard (best lanes, best brokers, empty-mile %, weekly profit) | Met | FR8, FR9 below; `analytics/` |
| Plan and track with a Gantt chart | In progress | Gantt chart in the report, compared with the dates in the Git history |
| Black-box testing and evaluation against objectives | Testing met; evaluation with users in progress | [testing.md](testing.md), [test-results.md](test-results.md): 149 automated tests; manual checks M-01 to M-07 are open |

## Scope items

| In-scope item (PID) | Status | Where | Tests |
|---|---|---|---|
| Registration and secure login with dispatcher and manager roles | Met (plus broker and admin roles) | `accounts/` | TC-01, TC-35–TC-38 |
| Manage loads, drivers, trucks (add, edit, delete, list) | Met | `dispatch/views.py` | TC-02, TC-03 |
| Assign a load to a driver and a truck | Met | `dispatch/services.py` | TC-04 |
| Status board (Available, Dispatched, In transit, Delivered) | Met | `/board/` | TC-07 |
| Decision engine (real rate/mile incl. empty miles, cost/profit vs benchmark, HOS, Accept/Negotiate/Reject) | Met | `engine/core.py`, `/settings/` for the benchmark | TC-06, TC-11–TC-23 |
| Analytics dashboard (best lanes, best brokers, empty-mile %, weekly gross and profit) | Met | `/dashboard/` | TC-08 |
| Reports (loads by status, per driver, total miles for a selected week) | Met | `/reports/` | TC-09 |
| Telegram bot for driver status updates and POD (should-have) | Met | `telegram_bot/` | `tests/test_telegram_bot.py`, M-02 |

## Functional requirements

FR1 to FR10 come from the PID. FR11 was an optional item of the PID. FR12 to FR16 were added after the second iteration.

| FR | Requirement | Code | Tests | Status |
|---|---|---|---|---|
| FR1 | Register and log in securely, with roles | `accounts` | TC-01, TC-35, TC-38 | Met |
| FR2 | Add, edit, delete and list loads | `dispatch` | TC-02 | Met |
| FR3 | Add, edit and list drivers and trucks | `dispatch` | TC-03 | Met |
| FR4 | Assign a load to a driver and a truck | `dispatch` | TC-04, TC-44, TC-45 | Met |
| FR5 | Update the status of a load | `dispatch` | TC-05, TC-46 to TC-48 | Met |
| FR6 | Enter a load offer, get a profitability result and Accept/Negotiate/Reject | `engine` | TC-06, TC-11 to TC-23, TC-42, TC-43, TC-53, TC-56, TC-57, TC-60 | Met |
| FR7 | Status board of loads by stage | `dispatch` | TC-07 | Met |
| FR8 | Manager dashboard: best lanes, best brokers, empty-mile %, weekly profit | `analytics` | TC-08 | Met |
| FR9 | Manager reports: loads by status, loads per driver, total miles for a week | `analytics` | TC-09 | Met |
| FR10 | Administrator manages user accounts | `accounts` | TC-10 | Met |
| FR11 | Drivers receive loads, update the status, and send the delivery document in Telegram | `telegram_bot` | TB-01, TB-02, TC-39, TC-49, TC-50; M-02 | Met; M-02 open |
| FR12 | Search loads by place, distance, equipment, dates, weight, and minimum rate, with a recommendation on every result | `loadboard` | TC-24 to TC-27, TC-29, TC-52, TC-54, TC-58 | Met |
| FR13 | Book a load into the TMS at the agreed rate | `loadboard` | TC-28, TC-51 | Met |
| FR14 | Email one or many brokers with a prepared or AI-drafted text | `copilot` | TC-30 to TC-32, TC-55, TC-59; M-03, M-04 | Met; M-03, M-04 open |
| FR15 | Prepare a broker call with a target and a lowest rate, and log the result | `copilot` | TC-33 | Met |
| FR16 | Browse a directory of brokers with contacts, lanes, and average rates | `copilot` | TC-34 | Met |

## Architecture (PID "System Architecture")

| PID layer | Status | Where |
|---|---|---|
| Presentation: HTML + Bootstrap, charts | Met | `templates/`, Bootstrap 5, Chart.js |
| Application/API: REST API between front end and server | Met | [api.md](api.md): `/api/evaluate/` (used live by the load-offer page), `/api/loadboard/search/`, `/api/loads/` |
| Business logic: engine, assignment, reporting | Met | `engine/core.py`, `dispatch/services.py`, `analytics/metrics.py`, `loadboard/search.py` |
| Data: relational DB of loads, drivers, trucks, brokers, assignments, users | Met | SQLite and PostgreSQL (tests pass on both); [design.md](design.md) ERD |
| Python + Django, GitHub version control | Met | Django 5.2; GitHub repository |

## Out of scope (kept out, as the PID says)

| Out of scope | Status |
|---|---|
| External load boards (DAT, Truckstop), ELD, GPS | Not integrated. The load board is the platform's own marketplace |
| Payments, invoicing, accounting | Not built |
| Automated reading of rate confirmations (AI/OCR) | Not built |
| Mobile-native app | Not built; the website is responsive and drivers use Telegram |

## Beyond the PID (scope extension)

| Addition | Why it adds value |
|---|---|
| Load board: Search Loads/Trucks with DH-O/DH-D radius, lane rate, decision engine on every result | Applies the engine where dispatchers actually choose loads (DAT One-style) |
| AI Co-Pilot: AI-written broker emails, bulk email, Mailbox | Cuts repetitive typing (Neblo-style) |
| Call Assistant with target and walk-away rates, call log | Supports negotiation (Numeo-style) without an autonomous voice agent |
| Broker directory with lanes and average rates | Helps choose brokers (Numeo-style) |

## Known limitations

1. Distances come from a generalised public road network, not truck routing (no paid routing API).
2. The hours-of-service check is simplified (no 14-hour window, sleeper berth or 34-hour restart).
3. Demo marketplace data is invented; real loads would need DAT/Truckstop partner APIs.
4. Profit uses one cost-per-mile benchmark for the whole fleet, at today's setting (past loads are re-priced if it changes).
5. Single company per installation (no multi-tenant separation between carriers).
6. AI features need a paid Anthropic API key; without it the system uses templates.
7. Sean AI does not place phone calls itself; an AI voice agent needs telephony services and legal disclosure.
8. Usability has not been tested with real users yet (check M-07).
