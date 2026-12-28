# Black-box test plan

PID objective: *"To test the system using black-box testing and evaluate it against the project objectives."*

Each test below treats the system as a black box: it gives inputs through the web pages (or the
engine's public function) and checks only the visible output, never the internal code paths. Every
case is automated, so it can be re-run at any time; the latest real results are in
[test-results.md](test-results.md) (regenerate with `python scripts/test_report.py`).

## 1. Functional requirements (FR1–FR10)

Automated in `tests/test_requirements.py`.

| ID | Requirement (PID) | Steps and input | Expected result | Result |
|---|---|---|---|---|
| TC-01 | FR1 Register and log in securely | Register as dispatcher; log in with wrong then right password; register with password `123` | Account created with chosen role; wrong password refused; right password logs in; weak password rejected ("too short") | Pass |
| TC-02 | FR2 Add, edit, delete, list loads | Create load ref `NEW1`; change rate to 1,450; open list; delete; try delivery before pickup | Load saved, rate updated, shown in list, deleted; invalid dates rejected with a message | Pass |
| TC-03 | FR3 Add, edit, list drivers and trucks | Add driver Ali Karimov; edit phone and status; add truck 900 | Changes saved and shown in the Drivers and Trucks lists | Pass |
| TC-04 | FR4 Assign load to driver and truck | Assign available driver and truck to an available load | Load becomes *Dispatched* with that driver and truck | Pass |
| TC-05 | FR5 Update load status | Dispatched load → In transit → Delivered | Load *Delivered*; driver and truck available again | Pass |
| TC-06 | FR6 Load offer gives profit and recommendation | Offer $2,000, 450 loaded + 30 empty miles, 24 h window, press Evaluate | 480 total miles, $4.17 real rate/mile, $1,040 profit at $2.00/mi cost, **Accept** | Pass |
| TC-07 | FR7 Status board by stage | Open the board | Four columns Available, Dispatched, In transit, Delivered; the load in Available | Pass |
| TC-08 | FR8 Manager dashboard | Manager opens dashboard (4 weeks) with one $2,500 load of 800 miles (20 empty); then another broker gets two loads at a lower rate | 1 load, $2,500 gross, $900 profit, 2.5% empty miles, broker and lane listed, chart totals $2,500; then the single load no longer leads the lists | Pass |
| TC-09 | FR9 Manager reports | Assign the load, then open this week's report | 1 load Dispatched; driver Ali K: 1 load, 800 miles; week total 800 miles | Pass |
| TC-10 | FR10 Admin manages users | Admin changes a user's role to manager and deactivates them; a dispatcher opens Users | Role and active flag saved; the admin's own menu stays on the page; dispatcher gets *403 No access* | Pass |

## 2. Decision engine: boundary values and equivalence classes

Automated in `tests/test_engine.py`. Exact limits (`ExactLimitTests`) were added after mutation testing, see
section 6. Settings: cost $2.00/mi, target profit $0.50/mi (target $2.50/mi), negotiation band 15%, average speed
50 mph, 4 h loading/unloading.

| ID | Class / boundary | Input | Expected | Result |
|---|---|---|---|---|
| TC-11 | Real rate includes empty miles | $2,500, 900 loaded + 100 empty | Posted $2.78/mi, real $2.50/mi, cost $2,000, profit $500, 10% empty | Pass |
| TC-12 | Boundary: exactly at target | $2,500 for 1,000 mi | **Accept** | Pass |
| TC-13 | Inside negotiation band | $2,200 for 1,000 mi (12% under target) | **Negotiate**, counter-offer $2,500 | Pass |
| TC-14 | Below the band, below break-even | $1,500 for 1,000 mi | **Reject**, warning "Below break-even" | Pass |
| TC-15 | Deadhead turns a good rate into Negotiate | $2,900, 1,000 loaded + 300 empty | Real $2.23/mi → **Negotiate**, empty-miles warning (23% > 20%) | Pass |
| TC-16 | Counter-offer rounding | Target $1,025 | Rounded to $25 steps: $1,025 | Pass |
| TC-17 | HOS: one shift | 8 h driving + 4 h dock | 12 h minimum transit | Pass |
| TC-18 | HOS: two shifts | 22 h driving | 33 h (2 × 11 h + 2 × 30 min breaks + 10 h rest) | Pass |
| TC-19 | HOS infeasible beats a great rate | $5,000, 1,100 mi, 24 h window | **Reject** (needs 37 h) | Pass |
| TC-20 | HOS tight window | 400 mi, 13 h window (needs 12 h) | Accept with "tight" warning | Pass |
| TC-21 | Not enough 70-hour cycle hours | 10 h left, needs 24 h | **Reject** | Pass |
| TC-22 | No dates given | No pickup/delivery | Hours "not checked" + warning | Pass |
| TC-23 | Invalid input | 0 loaded miles | Error, no result | Pass |
| TC-42 | Boundaries of target and band | $2,500 / $2,499.99 / $2,125 / $2,124.99 for 1,000 mi | Accept / Negotiate / Negotiate / Reject | Pass |
| TC-43 | Reason just below target | $2,499 and $2,499.99 for 1,000 mi | Reason says "$1 short" and "$0.01 short" (both round to $2.50/mi) | Pass |

## 3. Load board and AI Co-Pilot (selected)

Automated in `tests/test_loadboard.py` and `tests/test_copilot.py`.

| ID | Feature | Input | Expected | Result |
|---|---|---|---|---|
| TC-24 | DH-O radius | Search Dallas, DH-O 100 | Fort Worth load (32 mi) found; Houston (240 mi) not; Houston found at DH-O 300 | Pass |
| TC-25 | Filters | Destination Memphis; equipment Van | Only matching loads | Pass |
| TC-26 | Minimum $/mile | Min $2.00 | Cheap load and "call for rate" loads excluded | Pass |
| TC-27 | Hidden loads | Past pickup date; already booked | Not shown | Pass |
| TC-28 | Book load | Book at $2,600 with 12 mi DH-O | Load created in TMS with that rate and deadhead; posting marked booked; second booking refused | Pass |
| TC-29 | Lane rate accuracy | Two Dallas→Atlanta loads | Average $/mi exact (catches a real SQLite integer-division bug found during testing) | Pass |
| TC-30 | Email broker | Send from a load; a load that already pays more than the target | Email delivered, reply-to set to dispatcher, saved in Mailbox; the text asks for the target, and never for less than the posted rate | Pass |
| TC-31 | Bulk email | 2 loads, one without email | 1 email sent, other marked "phone only"; the email asks for the target or the posted rate, whichever is higher | Pass |
| TC-32 | AI request | Fake Claude client | The configured model, structured JSON output, fallback enabled; refusal, bad JSON or network error → template used | Pass |
| TC-33 | Call Assistant | Open, log "Got a rate $2,700" | Target and walk-away shown; the script never asks for less than the posted rate; call saved; $2,700 pre-filled for booking | Pass |
| TC-34 | Broker directory stats | Filter by state TX | Correct load count and average (no double counting) | Pass |
| TC-59 | Email that cannot be sent | Mail server does not answer | Email kept as *failed* with the reason; the user is told; no server error | Pass |
| TC-60 | Default cost per mile | Open the search page and the settings page; then save another cost | Both pages say that the cost is only the default, until another one is saved | Pass |
| TB-01 | Telegram bot (`tests/test_telegram_bot.py`) | Link with a code; press In transit and Delivered; send a photo | Chat linked, status changed, photo stored with the load | Pass |

## 4. Security and roles (non-functional)

| ID | Check | Expected | Result |
|---|---|---|---|
| TC-35 | Not logged in opens a page | Redirect to login | Pass |
| TC-36 | Broker opens carrier pages (board, loads, drivers, search, directory, API) | 403 No access | Pass |
| TC-37 | Manager tries to create a load or email a broker | 403 | Pass |
| TC-38 | Registration tries to pick the Admin role | Refused | Pass |
| TC-39 | Another Telegram chat presses a driver's status button | Refused, load unchanged | Pass |
| TC-40 | POD files opened without login | Redirect to login | Pass |
| TB-02 | Driver sends a file named `../../pod.pdf` to the bot | Name made safe; the bot answers | Pass |
| TC-41 | Deployment check (`DJANGO_DEBUG=0 python manage.py check --deploy`) | No issues (HTTPS-only cookies, HSTS, SSL redirect) | Pass (run manually) |

## 4a. Load status transitions (state transition testing)

Automated in `tests/test_dispatch.py` and `tests/test_telegram_bot.py`. Allowed changes are in
`ALLOWED_TRANSITIONS` (`dispatch/services.py`); see `docs/diagrams/load-states.png`.

| ID | Transition | Expected | Result |
|---|---|---|---|
| TC-44 | Available → Dispatched (assign) | Dispatched; driver On load, truck In use | Pass |
| TC-45 | Dispatched → Available (unassign) | Available; driver and truck freed; assignment kept as history | Pass |
| TC-46 | Dispatched → In transit → Delivered | Delivered; driver and truck freed | Pass |
| TC-47 | In transit → Dispatched (correction) | Dispatched; driver still On load | Pass |
| TC-48 | Available → Delivered, Dispatched → Delivered, In transit → Available, any change from Delivered, unknown status | Refused with a message | Pass |

## 4b. Reliability, data, and fairness

| ID | Check | Expected | Result |
|---|---|---|---|
| TC-49 | Telegram answers with an HTML error page (502) or a cut-off reply | The bot reports it and tries again; it does not stop | Pass |
| TC-50 | One bad Telegram update between good ones | Logged; the others are handled | Pass |
| TC-51 | Five dispatchers press Book on the same load at the same moment | One booking; the others are told it is taken | Pass (PostgreSQL) |
| TC-52 | Road-mileage table | Same both ways, never shorter than the straight line, no city hidden by the search box | Pass |
| TC-53 | Same load posted by five brokers with different names | Identical recommendation, reasons, and figures | Pass |
| TC-54 | Every search filter and sort order | Only matching loads, in the right order | Pass |
| TC-55 | AI draft uses a true number as the wrong kind of fact (the trip's miles as a price, the rate as a mileage) | Draft rejected, template used | Pass |
| TC-56 | Load posted without a delivery date | Legal hours "not checked" with a warning, never "feasible"; booking says that the date is an estimate | Pass |
| TC-57 | 1,437 miles by 17:00 the next day, one driver and team | One driver: Reject; team of two who take turns: Accept | Pass |
| TC-58 | Load 30 miles away in the results | "Real $/mi" includes the empty miles; the posted rate is in the tooltip | Pass |

## 5. Manual checks (for the report and demo video)

These need a person and a browser; record the date and outcome when you do them.

| ID | Check | How |
|---|---|---|
| M-01 | Works on a phone | Open the site on a phone (or Chrome DevTools at 390 px): sidebar becomes a menu, tables scroll |
| M-02 | Telegram bot end to end | Start with `start-telegram-bot.bat`, create a link code, link your phone, dispatch a load, tap In transit and Delivered, send a POD photo |
| M-03 | Real email | Configure Gmail (README), send one email to yourself from a load |
| M-04 | AI writing | Set `ANTHROPIC_API_KEY`, press Write with AI on an email and a call script |
| M-05 | Other browsers | Open the main pages in Edge, Firefox, and Safari (the automatic checks use Chromium only) |
| M-06 | Keyboard only | Find and book a load without a mouse: Tab, arrows, Enter |
| M-07 | Usability | Ask 5–10 dispatchers to find and book a load; time it and note problems (feeds the evaluation chapter) |

## 6. Quality measurements

Every figure can be reproduced with the script named in the table.

| Measurement | Result | How |
|---|---|---|
| Strength of the engine's tests (mutation testing) | All 78 deliberate mistakes noticed. Before `ExactLimitTests` was added: 42 of 77 at that time (55%), although the tests already ran 99% of the engine's lines | `python scripts/mutation_test.py` |
| Load search speed (median of 20) | 11–153 ms with 862 loads and 33–374 ms with 19,273, depending on how wide the search is; always under 1 s | `python scripts/performance.py` |
| Sensitivity of the recommendations | See the report's evaluation chapter | `python scripts/engine_experiments.py` |
| Distance estimate of the first version (straight line × 1.17) against road miles | Average error 4.2%; 94% of city pairs within 10%; worst −52% around Lake Michigan. Replaced by a table of road miles | `python scripts/distance_accuracy.py` (needs the road data file) |
| Accessibility (axe-core, WCAG 2.2 A and AA rules, 26 pages at 1440 and 390 px) | 24 pages had a problem before the fixes, none after. Automatic tools find only part of all problems, so a manual check is still needed | `node scripts/accessibility.js` |
| Layout at 320 to 1920 px wide | No page scrolls sideways | `node scripts/accessibility.js` |
| Six dispatchers book the same load at once, 60 loads | Every load booked once, 300 requests refused with a message, no server error. SQLite without the early write lock: almost 300 server errors | `python scripts/booking_race.py` |
| Known vulnerabilities in the packages | None after the update to Django 5.2.20; 47 in 5.2.7 | `pip-audit -r requirements.txt` (GitHub Actions runs it weekly) |

## 7. PostgreSQL

The GitHub Actions workflow runs the whole suite on SQLite and on PostgreSQL 16. To do it yourself, set
`POSTGRES_DB`, `POSTGRES_USER` and `POSTGRES_PASSWORD`, then `python manage.py test`. TC-51 needs row
locks, so it is skipped on SQLite. There, a transaction locks the whole database at its start instead
(`transaction_mode: IMMEDIATE` in the settings), which gives the same result.
