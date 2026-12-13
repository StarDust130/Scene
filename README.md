<div align="center">
  <img src="apps/web/public/logo.png" alt="Scene logo" width="100" />
  <h1>Scene</h1>
  <h3>Your city. Your people. Your scene.</h3>
  <p><b>Good stories deserve a front-row seat.</b></p>
  <p>A Bengaluru-first entertainment discovery and booking experience —<br/>from finding your next film to holding your very own digital ticket.</p>
  <p>
    <a href="https://scene.chandrashekhar.me"><b>Explore Scene ↗</b></a> ·
    <a href="https://scene-63e43e00c3eb.herokuapp.com/docs">API reference</a> ·
    <a href="#-quick-start">Run locally</a> ·
    <a href="docs/architecture.md">Architecture</a>
  </p>
  <a href="https://github.com/StarDust130/Scene/actions/workflows/ci.yml"><img src="https://github.com/StarDust130/Scene/actions/workflows/ci.yml/badge.svg" alt="Quality checks" /></a>
  <img src="https://img.shields.io/badge/React-19-151512?style=flat-square&logo=react&logoColor=61DAFB" alt="React 19" />
  <img src="https://img.shields.io/badge/FastAPI-Python_3.12-151512?style=flat-square&logo=fastapi&logoColor=009688" alt="FastAPI Python 3.12" />
  <img src="https://img.shields.io/badge/PostgreSQL-17-151512?style=flat-square&logo=postgresql&logoColor=white" alt="PostgreSQL 17 in development" />
  <img src="https://img.shields.io/badge/coverage-90%25-D8FA68?style=flat-square" alt="90% API statement coverage at 4457553" />
  <br/><br/>
  <img src="docs/screenshots/phase-5cd/home-1440.jpg" alt="Scene discovery home, captured locally" width="100%" />
  <sub>Discover something worth going out for. · Local product capture</sub>
</div>

---

> [!NOTE]
> Scene was built for the **Incubyte Software Craftsperson assessment**. Film and cinema metadata draw on real sources; screenings, seat layouts, prices, availability and reservations are simulated. No payment is collected, and Scene tickets do not grant admission to a real venue.
>
> The linked deployment is a demonstration environment. Full production booking parity has not been independently verified in this review.

## 🍿 The experience

Scene explores what happens when an entertainment app feels delightful on the surface and remains consistent underneath. It combines a cinematic customer experience, an operational workspace and a PostgreSQL-backed reservation engine in one modular application.

<table>
  <tr>
    <td align="center" width="33%"><img src="apps/web/public/assets/retro-projector.webp" width="104" alt="Projector illustration"/><br/><b>Discover</b><br/><sub>Films, trailers, cinemas and local events.</sub></td>
    <td align="center" width="33%"><img src="apps/web/public/assets/retro-seat-selection.webp" width="104" alt="Cinema seats illustration"/><br/><b>Choose your seat</b><br/><sub>Showtimes, auditorium layouts and availability.</sub></td>
    <td align="center" width="33%"><img src="apps/web/public/assets/retro-digital-ticket.webp" width="104" alt="Digital ticket illustration"/><br/><b>Make it yours</b><br/><sub>Reservations, QR references and downloadable tickets.</sub></td>
  </tr>
</table>

### A night out, in four steps

<table>
  <tr>
    <td width="25%"><img src="docs/screenshots/phase-5cd/film-390.jpg" alt="Mobile movie detail" width="100%"/></td>
    <td width="25%"><img src="docs/screenshots/phase-5cd/times-390.jpg" alt="Mobile cinema and showtimes" width="100%"/></td>
    <td width="25%"><img src="docs/screenshots/phase-5cd/seats-390.jpg" alt="Mobile seat selection" width="100%"/></td>
    <td width="25%"><img src="docs/screenshots/phase-5e/digital-ticket-390.jpg" alt="Mobile digital ticket" width="100%"/></td>
  </tr>
  <tr>
    <td align="center"><b>01 · Pick a film</b></td>
    <td align="center"><b>02 · Find a show</b></td>
    <td align="center"><b>03 · Select seats</b></td>
    <td align="center"><b>04 · Get your ticket</b></td>
  </tr>
</table>

### The other side of the screen

The administrator workspace manages film metadata, cinema screens, schedules, general events, inventory and booking analytics. Management actions use the same underlying catalogue and inventory services as the customer experience.

<table>
  <tr>
    <td width="50%"><img src="docs/screenshots/phase-5cd/films-admin-1440.jpg" alt="Administrator film management" width="100%"/><br/><sub><b>Catalogue studio</b> — film and metadata management</sub></td>
    <td width="50%"><img src="docs/screenshots/phase-5e/analytics-1440.jpg" alt="Administrator analytics dashboard" width="100%"/><br/><sub><b>Operations dashboard</b> — PostgreSQL-backed analytics</sub></td>
  </tr>
  <tr>
    <td><img src="docs/screenshots/phase-5cd/layout-1440.jpg" alt="Administrator auditorium layout" width="100%"/><br/><sub><b>Auditorium editor</b> — screen templates</sub></td>
    <td><img src="docs/screenshots/phase-5cd/schedule-1440.jpg" alt="Administrator schedule editor" width="100%"/><br/><sub><b>Scheduling</b> — showtimes and conflict checks</sub></td>
  </tr>
</table>

All screenshots above are existing local application captures, not design mockups or proof of current live deployment behaviour. [More screenshots](docs/screenshots/)

## ✨ What's inside

| Customer experience | Engineering underneath |
| --- | --- |
| Email/password, optional SMS OTP and isolated customer demo sessions | Argon2id, short-lived JWTs, shared PostgreSQL authentication counters |
| Bengaluru discovery, movie detail pages, trailers and search | Curated seasonal data, optional OMDb enrichment, OpenStreetMap cinema metadata |
| Cinema, date, language, price and time filters | Persisted film/cinema/screen relationships and timezone-aware scheduling |
| Interactive seat maps and quantity-based event booking | Transactional allocation, row locks and a unique active-seat constraint |
| Checkout, reservation history and cancellation | Exact decimal prices, ownership checks, idempotency and atomic inventory restoration |
| QR ticket references, PDF export, print and share affordances | Stored booking details, historical seat labels and cancellation state |
| Admin catalogue, screen layouts, inventory and analytics | Server-side role checks on management routes, PostgreSQL aggregates and archival history |

## 🎨 A little personality

The visual language is inspired by cinema marquees and retro ticket stubs: ink-black backgrounds, electric lime actions, warm paper, coral accents, bold typography and playful illustrations. The interface uses Space Grotesk and Plus Jakarta Sans, responsive layouts, labelled controls, visible focus states and reduced-motion support.

<div align="center">
  <img src="apps/web/public/assets/happy-popcorn.webp" alt="Popcorn" width="84" />
  <img src="apps/web/public/assets/film-reel-lavender.webp" alt="Lavender film reel" width="84" />
  <img src="apps/web/public/assets/cinematic-ticket.webp" alt="Cinema ticket" width="84" />
  <img src="apps/web/public/assets/comedy-microphone.webp" alt="Microphone" width="84" />
  <img src="apps/web/public/assets/seat-lime.webp" alt="Lime cinema seat" width="84" />
  <br/>
  <sub>From the <a href="apps/web/public/assets/">Scene illustration library</a></sub>
</div>

| Ink | Paper | Electric lime | Coral | Violet |
| --- | --- | --- | --- | --- |
| `#151512` | `#F7F4E9` | `#D8FA68` | `#FF795E` | `#C5AEFA` |

## 🏗️ Architecture

A **modular monolith**, deliberately. The frontend and API deploy independently, but reservations, schedules and inventory share one authoritative relational datastore. There is no separate cache service, queue, microservice fleet or payment gateway to operate.

```mermaid
flowchart LR
    U[Customer / Admin] --> W[React + TypeScript<br/>Vite SPA · Vercel]
    W -->|HTTPS / REST / JWT| A[FastAPI · Heroku]
    A --> AUTH[Identity & rate limits]
    A --> CAT[Catalogue & scheduling]
    A --> BOOK[Booking & seat allocation]
    A --> MET[Analytics & event management]
    AUTH --> DB[(PostgreSQL · Supabase)]
    CAT --> DB
    BOOK --> DB
    MET --> DB
    CAT -.-> OM[OMDb metadata]
    OSM[Bundled OSM venue data] -.-> CAT
    AUTH -.-> SMS[Message Central VerifyNow]
    J[Maintenance CLI] --> CAT
    J --> BOOK
    J --> AUTH
```

Provider integrations are optional. The seasonal catalogue and cinema import run without an OMDb key. The same booking model supports general events and assigned-seat movie screenings. See [architecture notes](docs/architecture.md) for transaction ownership, schema and implementation history.

### Technology stack

| Layer | Tools |
| --- | --- |
| Web | React 19, TypeScript, Vite, React Router, Tailwind CSS 4, Motion, Lucide, shadcn-style components |
| API | Python 3.12, FastAPI, Pydantic Settings, Uvicorn, structlog |
| Persistence | PostgreSQL, SQLAlchemy 2, psycopg 3, Alembic |
| Authentication | JWT, Argon2id, optional Message Central VerifyNow |
| Metadata & tickets | OMDb, OpenStreetMap-derived venue data, QRCode, jsPDF |
| Quality | pytest, Vitest, Testing Library, Playwright, Ruff, Pyright, ESLint |
| Tooling & hosting | uv, npm workspaces, Docker Compose, GitHub Actions, Vercel, Heroku, Supabase |

## 🎟️ The interesting engineering: booking the last seat

Two customers may click the same seat at almost the same instant. A fast UI is not enough; the database must decide which reservation wins.

```mermaid
sequenceDiagram
    participant UI as Customer UI
    participant API as Booking service
    participant DB as PostgreSQL
    UI->>API: Book seats + idempotency key + expected price
    API->>DB: Begin transaction; lock user for keyed/demo request
    API->>DB: Check existing request; lock event for new booking
    API->>DB: Recheck current time, price, inventory and seats
    alt Valid new reservation
        API->>DB: Insert booking and active allocations
        API->>DB: Update availability; commit
        API-->>UI: 201 + stored reservation and total
    else Same request already committed
        API-->>UI: Return original booking
    else Conflict or invalid input
        API->>DB: Roll back transaction
        API-->>UI: Error; refresh availability where appropriate
    end
```

The invariants that matter:

- **Atomic inventory:** booking, allocation and availability changes commit together. Failed writes roll back together.
- **No double allocation:** event-level row locking coordinates writers; a partial unique index protects active seat allocations.
- **Safe retries:** a user-scoped idempotency key replays the stored booking and rejects conflicting reuse.
- **Price integrity:** the server calculates the total using exact decimal money; historical unit and total prices are retained.
- **Time and ownership:** eligibility is checked using a fresh database timestamp after lock acquisition; cancellation requires the owner and a future event.
- **Exactly-once restoration:** cancellation and demo expiry release allocations and restore inventory without deleting booking history.

For assigned-seat screenings, the design maintains:

```text
available seats + active allocations + simulated blocked seats = capacity
```

For general events, inventory is quantity-based. There are no temporary seat holds; selection becomes a reservation only after the database commits.

**Read the code:** [booking service](apps/api/src/scene_api/booking_service.py) · [seat allocation](apps/api/src/scene_api/seats.py) · [seat schema](apps/api/src/scene_api/db/seat.py) · [booking tests](apps/api/tests/test_bookings.py) · [seat tests](apps/api/tests/test_seats.py)

### Scheduling and catalogue generation

The curated season imports film metadata and Bengaluru venues, then generates simulated screenings over a rolling seven-day horizon. Scheduling respects Indian release dates and screen conflicts, including a 25-minute turnaround. Stable occurrence keys make repeated generation safe. The current seasonal generator commits each screen batch independently, refreshes conflict checks under an advisory transaction lock and prints progress; interrupted runs can resume without recreating committed occurrences.

A fresh local verification at commit `5cafe53` recorded **12 films, 18 cinemas, 36 screens, 1,008 screenings and 82,992 seat records**. These are reproducible seed-run observations, not fixed production counts or real cinema availability. [Catalogue service](apps/api/src/scene_api/catalogue.py) · [Verification report](docs/test-report.md)

## ⚡ Quick start

Prerequisites: Git, Node.js 24 LTS (22.12+ supported), npm, uv, Docker and Compose.

```bash
git clone https://github.com/StarDust130/Scene.git
cd Scene
bash setup.sh
docker compose up -d --wait db

(
  cd apps/api
  uv run alembic upgrade head
  uv run python -m scene_api.seed_events
  uv run python -m scene_api.cinema_import season
  # Optional: configure OMDB_API_KEY first, then run cinema_import omdb
  uv run python -m scene_api.cinema_import generate
)

npm run dev
```

| Service | Local URL |
| --- | --- |
| Web | <http://localhost:5173> |
| Swagger UI | <http://localhost:8000/docs> |
| Liveness | <http://localhost:8000/api/health> |
| Database readiness | <http://localhost:8000/api/health/ready> |
| PostgreSQL | `127.0.0.1:5433` (local only) |

The setup script creates ignored environment files and installs locked dependencies. The provided Compose database initializes separate `scene` and `scene_test` databases. If a pre-existing local volume lacks the test database, create it with `docker compose exec -T db psql -U scene -d scene -c 'CREATE DATABASE scene_test;'`.

### Reviewer walkthrough

<details open>
<summary><b>Customer demo — no SMS or personal details required</b></summary>
<br/>

For local review, set `DEMO_AUTH_ENABLED=true` in `apps/api/.env` and restart the API. Open the application, choose **Try demo**, then **Enter demo**. The demo form supplies phone `0000000000` and code `000000`.

1. Discover a film and open its showtimes.
2. Choose an upcoming date, cinema and seats (or select a quantity for a general event).
3. Confirm the simulated booking and inspect its ticket/reference.
4. Download the PDF from **My Bookings**, then cancel a future booking.
5. Return to the event to observe restored inventory.

A fresh isolated customer is created for each demo session. Default demo limits: four tickets per request, eight active tickets per account, shared event quotas and a 30-minute reservation lifetime. A demo ticket confers no admission rights.

</details>

<details>
<summary><b>Administrator review and optional SMS</b></summary>
<br/>

Provision an administrator from a trusted terminal **after fixing the authentication issue described below**:

```bash
cd apps/api
uv run python -m scene_api.provision_admin admin@example.com --name "Scene Admin"
```

Choose a unique password when prompted. Do not publish credentials. For optional SMS sign-in, configure Message Central VerifyNow customer ID and auth token in the API environment. Automated provider tests use test doubles and do not send SMS. The provider integration includes shared send quotas, cooldowns and challenge attempt limits.

</details>

## 🔌 API reference

The core assessment contract remains intact. Swagger provides the full request and response schemas.

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `POST` | `/api/auth/register` | Create customer |
| `POST` | `/api/auth/login` | Email/password token |
| `GET` | `/api/auth/me` | Current identity |
| `GET` | `/api/events` | Upcoming catalogue |
| `GET` | `/api/events/search` | Filters and pagination |
| `GET` | `/api/events/{id}` | Event details and optional seating |
| `POST` | `/api/events` | Admin event creation |
| `PUT` | `/api/events/{id}` | Admin event update |
| `DELETE` | `/api/events/{id}` | Admin event archival |
| `POST` | `/api/events/{id}/add-seats` | Admin general-event inventory increase |
| `POST` | `/api/events/{id}/book` | Quantity or assigned-seat reservation |
| `GET` | `/api/bookings/me` | Customer booking history |
| `POST` | `/api/bookings/{id}/cancel` | Owner cancellation |
| `GET` | `/api/cinema?discovery=true&city=Bengaluru` | Movie, venue, screen and showtime catalogue |
| `GET` | `/api/health` / `/api/health/ready` | Process and database health |

Example core booking body: `{"tickets": 2}`. Inventory addition: `{"seats": 50}`. Booking retries can use `Idempotency-Key`; assigned-seat bookings also support `seat_ids` and `expected_price`.

Every API response carries `X-Request-ID`. Structured logs correlate request IDs, route templates, durations and status codes. Standard error envelopes avoid returning unexpected internal exceptions to clients.

## 🧪 Built to be tested

The test strategy favours real PostgreSQL transactions for inventory correctness, not an in-memory substitute for database concurrency.

| Latest verified CI — 13 Dec 2026 | Result |
| --- | ---: |
| API integration and unit tests | **154 passed** |
| Mocked Playwright browser tests | **20 passed** |
| Live API + PostgreSQL Playwright tests | **10 passed** |
| API statement coverage | **90%** |
| Web unit tests, production build, lint and type checks | **Passed** |

Source: [Quality checks at `4457553`](https://github.com/StarDust130/Scene/actions/runs/49140160776). The older detailed [test report](docs/test-report.md) records its own tested revision (`5cafe53`), including three repeated concurrency runs of 23 tests each, a fresh-install rehearsal, migration checks and limitations. Green CI is not a security audit or proof of production parity.

```bash
npm run check
npm run test:api
npm run test:web
npm run build

# Browser suites, after installing Chromium
npx playwright install chromium --with-deps
npm run test:e2e -w @scene/web
SCENE_BOOKING_E2E=1 npm run test:e2e -w @scene/web
```

Tests use a dedicated PostgreSQL database ending in `_test`; each run creates and migrates a disposable schema. Never use the production database for tests.

## 📁 Project structure

```text
Scene/
├── apps/
│   ├── web/                     React/Vite customer & admin application
│   │   ├── public/assets/        Custom illustration library
│   │   ├── src/                 Routes, catalogue, seat maps, tickets
│   │   └── e2e/                 Playwright browser suites
│   └── api/                     FastAPI modular monolith
│       ├── src/scene_api/
│       │   ├── api/             HTTP endpoints and authorization
│       │   ├── db/              SQLAlchemy models and sessions
│       │   ├── booking_service.py
│       │   ├── catalogue.py
│       │   ├── inventory.py
│       │   ├── seats.py
│       │   └── config.py
│       ├── migrations/          Alembic schema history
│       ├── tests/               PostgreSQL integration tests
│       └── Procfile             Heroku release and web processes
├── docs/                        Architecture, evidence and screenshots
├── prompts/                     Original AI session exports and index
├── .github/workflows/           Continuous integration
├── compose.yaml                 Local PostgreSQL
├── vercel.json                  SPA build and routing
└── setup.sh                     Reproducible local setup
```

## ☁️ Deployment

| Service | Responsibility |
| --- | --- |
| Vercel | React SPA and static assets |
| Heroku | FastAPI, Uvicorn and Alembic release migrations |
| Supabase | Persistent PostgreSQL through the session pooler |

Public demo: <https://scene.chandrashekhar.me> · API documentation: <https://scene-63e43e00c3eb.herokuapp.com/docs>.

The API subtree is deployed separately from the frontend. GitHub Actions validates the repository but does not automatically deploy the API. With an existing Heroku app and the `heroku-api` remote configured:

```bash
git subtree push --prefix apps/api heroku-api main
```

The release phase applies Alembic migrations. Seed commands are separate and can be run using `heroku run -a YOUR_APP -- python -m scene_api.cinema_import season` and `heroku run:detached -a YOUR_APP -- python -u -m scene_api.cinema_import generate`. General events use `scene_api.seed_events`. Heroku uses `uv.lock` as its single dependency lockfile; do not reintroduce a competing `requirements.txt`.

Configure `APP_ENV=production`, `DATABASE_URL` (`postgresql+psycopg://` session pooler with TLS), a random `JWT_SECRET` and exact `CORS_ORIGINS` on Heroku. Configure only the public `VITE_API_BASE_URL` on Vercel. See [deployment instructions](docs/deployment.md), [API env example](apps/api/.env.example) and [web env example](apps/web/.env.example).

Schedule daily rolling catalogue generation and periodic demo inventory/auth counter cleanup (`scene_api.demo_inventory`, `scene_api.auth_limits`) using suitable infrastructure; the repository does not prove these jobs are configured on the live host. Verify readiness and the full customer journey after every deploy. Never reset production data as a deployment step.

## 🔐 Security and current limitations

> [!WARNING]
> At the inspected commit `4457553`, `POST /api/auth/admin-access` issues an administrator token without credentials when an administrator exists. This is an authentication bypass, independent of the customer demo flag. **Remove or secure this endpoint, restore authenticated admin sign-in, and redeploy before allowing public admin access.** CI success does not mitigate this defect. If deployed, restrict the live app until it is corrected. See [auth implementation](apps/api/src/scene_api/api/auth.py).

Other design boundaries and follow-up work:

- All tickets, screenings and inventory are demonstrations, not integrations with real cinema inventory or payments.
- The current session model uses tab-scoped bearer tokens; a copied token remains valid until its short expiry. Production should enforce HTTPS, appropriate proxy trust and a restrictive CSP.
- No temporary seat holds, external penetration test or formal accessibility certification is claimed.
- Production performance and deployment parity require live verification. Future work includes query optimization, reliable scheduled maintenance, telemetry and load testing.
- Metadata and artwork have their own source/rights considerations. See the [source and catalogue verification](docs/phase-5c-verification.md).

## 📚 Engineering notebook

| Document | What it contains |
| --- | --- |
| [Requirements](docs/requirements.md) | Assessment contract and implementation checklist |
| [Architecture](docs/architecture.md) | Design decisions, schema and transaction boundaries |
| [Phase 4 verification](docs/phase-4-verification.md) | Booking rules, contention and cancellation |
| [Phase 5C](docs/phase-5c-verification.md) · [Phase 5D](docs/phase-5d-verification.md) | Metadata, scheduling and assigned-seat inventory |
| [Phase 5E](docs/phase-5e-verification.md) | Tickets and analytics |
| [Test report](docs/test-report.md) | Historical measured results and limitations |
| [Deployment guide](docs/deployment.md) | Environment variables, release and operations |
| [AI working rules](AGENTS.md) · [Roadmap](ROADMAP.md) | Development process |
| [AI transcript index](prompts/README.md) | Original exports and remaining manual exports |

## My AI Usage

Scene was developed with AI-assisted engineering. The owner chose the requirements, product direction, technical constraints, design language and verification approach; generated code was reviewed and iterated with tests rather than accepted as automatically correct.

**Tools and contributions**

- **ChatGPT** — generated the initial scaffold and helped with early planning, architecture discussion, deployment troubleshooting and README presentation.
- **Codex** — reviewed the Phase 1 backend, reproduced database-isolation, credential-handling and error-response defects with failing regression checks, and then verified the fixes against PostgreSQL. Codex also implemented the Phase 5A/5B discovery, booking, admin and responsive interface, browser tests, fixtures and documentation. Later commits include screening generation improvements and browser-test updates.
- **OpenCode with DeepSeek V4.1 Flash** — implemented the Phase 1 backend foundation (typed settings, SQLAlchemy/psycopg, Alembic, structured logging, request IDs, consistent errors, health/readiness and real-PostgreSQL test isolation). In Phase 6 it fixed the CI lint regression by restoring city discovery and sign-out behaviour, removed the duplicate demo flag, ran and recorded the verification matrix, audited the API and Git history, and prepared the README, test report, AI-session index and deployment configuration.

**Direction, review and workflow impact**

The owner supplied the assessment requirements, chose the Bengaluru/movie extension, set the TDD and commit rules, reviewed the output and approved delivery steps. AI output was treated as a draft: tests were run against real PostgreSQL, failures were reproduced before fixes, and screenshots/results were captured from the running application. PostgreSQL tests found contention and rollback defects that SQLite mocks would have hidden. The workflow uses small Conventional Commits, with RED, GREEN and refactor stages recorded where they genuinely occurred.

**Honest history and lessons**

Phase 1 was implemented in the working tree without separate RED/GREEN commits and the local history was later reorganized by feature; it does not claim a retroactive test-first sequence. Later hardening work has explicit failing-test and passing-test commits. The main lessons were to keep browser-visible behaviour covered when fixing lint, treat live browser suites as part of CI evidence, and verify seeds and migrations from a clean checkout. Production troubleshooting further exposed the importance of database round trips, resumable batch generation and deployment parity. Passing functional tests is not sufficient to demonstrate secure authentication.

**Original sessions**

The OpenCode Phase 6 JSON export and Codex sessions are retained in [prompts/](prompts/README.md). The checked-in index still identifies ChatGPT and earlier standalone DeepSeek conversations as requiring manual native export or full public share links. The archive is not claimed to be complete. Preserve original sessions, including later relevant work; redact only permitted sensitive information and do not substitute summaries for required transcripts.

---

<div align="center">
  <img src="apps/web/public/assets/popcorn-ticket.webp" alt="Popcorn and ticket illustration" width="100" />
  <p><b>See you at the movies.</b></p>
  <p>Built by <a href="https://github.com/StarDust130">Chandrashekhar Yadav</a> · <a href="https://chandrashekhar.me">Portfolio</a></p>
  <sub>Made for the joy of going out, and the craft of making software work.</sub>
</div>
