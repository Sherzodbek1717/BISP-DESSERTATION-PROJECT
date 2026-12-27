# System design

PID objective: *"To design the interface, database, and system architecture, producing interface
prototypes and an entity-relationship diagram."* Most diagrams are drawn by `scripts/diagrams.py`, the use case
diagram by `scripts/use_case_diagram.py`, and the full ERD and the sequence diagram from Mermaid
sources (`docs/diagrams/*.mmd`, which GitHub renders and you can edit at mermaid.live).

## 1. Business process: as-is and to-be

**As-is** (small carriers today, from the PID rationale): many browser tabs, rates worked out by hand,
details re-typed into spreadsheets, driver updates scattered across chat apps.

![As-is process](diagrams/process-as-is.png)

**To-be** with Sean AI: one search scored by the decision engine, AI-assisted broker contact,
one-click booking into the TMS, Telegram updates from drivers, reports that update themselves.
The red numbers in the as-is diagram mark the five problems that the project addresses: several
boards, guessed profit, re-typing, scattered driver messages, and late or missing profit figures.

![To-be process](diagrams/process-to-be.png)

## 2. Use cases

Five actors: dispatcher (main user), broker, manager, administrator and driver (Telegram only).

![Use cases](diagrams/use-cases.png)

## 3. Architecture

The layered architecture from the PID. Business rules live in plain Python modules
(`engine/core.py` has no Django imports), so they can be tested on their own and reused by the web
pages, the JSON API and the Telegram bot.

![Architecture](diagrams/architecture.png)

| Decision | Choice | Reason |
|---|---|---|
| Framework | Django 5.2 (LTS) | Built-in authentication, admin, ORM, forms and CSRF protection; long-term support |
| Database | SQLite by default, PostgreSQL by setting `POSTGRES_DB` | Zero setup for students and markers; the whole test suite passes on both |
| Front end | Server-rendered templates + Bootstrap 5, small JavaScript | Fast, works without a build step, responsive on phones; the files are stored in the project (`static/vendor/`), so it also works offline |
| Business logic | Pure Python modules | Unit-testable; one source of truth for every channel |
| AI | Claude API, structured JSON output, fallback model, templates when no key | Reliable output format; the app never breaks without AI |
| Driver channel | Telegram bot (long polling) | Drivers already use Telegram; no app to install; works without a public URL |
| Distances | Table of road miles between 136 cities, worked out from public road data | Free and instant; a routing API would cost money. The first version used straight-line miles × 1.17, which was over 10% wrong for 6% of city pairs |

## 3a. Decision engine logic

![Decision engine](diagrams/engine-decision.png)

## 3b. Load life cycle (state diagram)

![Load states](diagrams/load-states.png)

## 3c. AI drafting safeguards

Load facts are escaped and wrapped in a `<load_details>` block that the model is told to treat as
data only, and every dollar amount, mileage and MC number in the draft must appear in the trusted
facts or the dispatcher's note, otherwise the template is used.

![AI safeguards](diagrams/ai-safeguards.png)

## 4. Booking a load (sequence)

![Booking sequence](diagrams/booking-sequence.png)

## 5. Database (entity-relationship diagram)

The main tables and their key fields:

![Core ERD](diagrams/erd-core.png)

The full diagram is generated from the actual Django models, so it always matches the code (Django's
built-in permission fields on User are left out for clarity).

![ERD](diagrams/erd.png)

Design notes:

- **Normalised to 3NF.** Brokers, drivers and trucks are stored once and referenced by foreign keys.
- **Assignment** links one load to one driver and one truck. A partial unique constraint allows only
  one *active* assignment per load, while keeping reassignment history.
- **Derived values are calculated, not stored**: a broker's average rate per mile, loads given,
  total miles and profit come from queries, so they cannot go out of date (PID entity "Broker" listed
  them as attributes).
- **LoadPosting** (marketplace) is separate from **Load** (the carrier's booked freight). Booking
  copies a posting into a Load and links them one-to-one.
- **CompanySettings** is a single-row table holding the editable cost-per-mile benchmark and other
  engine settings.
- **Database constraints** back up form validation: delivery after pickup, unique unit numbers,
  unique broker names, unique Telegram chats.

## 6. Interface

![Navigation map](diagrams/navigation-map.png)

Screenshots of the implemented interface (replacing paper prototypes) are in `docs/screenshots/`:
Search Loads, load details, Search Trucks, Email broker, Call Assistant, Broker Directory, status
board, dashboard and the phone layout. Design principles: a dark sidebar like DAT One and Neblo, one
primary action per screen, colour used only for meaning (green Accept, amber Negotiate, red Reject),
large tap targets on phones, keyboard-accessible rows. The first version (October 2026) is kept in
`v1-board.png` and `v1-offer.png` for comparison.

To regenerate the ERD after changing models: `python scripts/erd.py > docs/diagrams/erd.mmd`.
