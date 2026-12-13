# Scene

Your city. Your people. Your scene.

A demo entertainment booking application for the Incubyte software craftsmanship assessment. Actual movie/venue metadata is planned; demo screening schedules, seating, pricing and ticket reservations will not represent live cinema inventory or real sales.

**Status:** Scene supports authentication, event discovery, transactional demo bookings and admin event management on PostgreSQL.

## Prerequisites

- Node.js 24 LTS (or 22.12+), npm, Git, uv, Docker with Compose.
- A running PostgreSQL container (provided by `compose.yaml`).

## First-time setup

```bash
bash setup.sh
docker compose up -d --wait db
(cd apps/api && uv run alembic upgrade head && uv run python -m scene_api.seed_events)
npm run dev
```

This initializes a new Git repository if none exists, installs frontend packages, syncs Python dependencies and creates local env files. The supplied lockfiles pin the dependency versions. Local environment files are ignored by Git.

The PostgreSQL container creates the `scene` development database and the `scene_test` test database on first initialization. If an older Docker volume already exists without `scene_test`, create it once:

```bash
docker compose exec -T db psql -U scene -d scene -c 'CREATE DATABASE scene_test;'
```

## Local development

```bash
docker compose up -d db
npm run dev
```

- Frontend: http://localhost:5173
- API docs: http://localhost:8000/docs
- Liveness: http://localhost:8000/api/health
- Database readiness: http://localhost:8000/api/health/ready

The local database is exposed only on loopback port 5433. Local-only credentials are documented in the env example. Never use these credentials in deployment.

## API foundation

| Method | Path | Behaviour |
| --- | --- | --- |
| GET | `/api/health` | Process liveness; does not touch the database. |
| GET | `/api/health/ready` | Executes `SELECT 1` against PostgreSQL; returns `503` if unavailable. |

Every response includes an `X-Request-ID` header. A safe incoming value is preserved; otherwise the API generates one. Request-scoped structured logs include that ID, the method, route template, status and duration. When running Uvicorn directly, use `--no-access-log` to keep its access logger from recording raw URLs and query strings.

Errors use one shape:

```json
{
  "error": {
    "code": "not_found",
    "message": "Not Found"
  },
  "request_id": "7b63a2c6bc4c47a5b0da445853ae2ae5"
}
```

Validation errors add a `details` array. Unexpected errors return a generic message and never expose internal exception text to clients.

## Configuration

The API reads `apps/api/.env` (gitignored) and process environment variables. Only `.env.example` is committed.

| Variable | Required | Purpose |
| --- | --- | --- |
| `APP_ENV` | No | `development` (default), `test` or `production`. |
| `DATABASE_URL` | Outside test | Development/production SQLAlchemy URL using `postgresql+psycopg`. |
| `TEST_DATABASE_URL` | In test | Dedicated test database; its name must end with `_test`. |
| `CORS_ORIGINS` | No | JSON list, for example `["http://localhost:5173"]`. |
| `LOG_LEVEL` | No | `DEBUG`, `INFO` (default), `WARNING`, `ERROR` or `CRITICAL`. |
| `JWT_SECRET` | In production | Signing key for access tokens. Generate it with `openssl rand -hex 32`. Development can use an ephemeral signing key. |
| `OMDB_API_KEY` | No | Reserved for server-side OMDb movie metadata, posters, ratings and descriptions in the movie discovery phase. |
| `DEMO_AUTH_ENABLED` | No | Defaults to `false`. Set to `true` to enable fresh, isolated reviewer sessions. |
| `MESSAGE_CENTRAL_CUSTOMER_ID` | No | VerifyNow customer ID. Set along with the server-side auth token to enable SMS sign-in. |
| `MESSAGE_CENTRAL_AUTH_TOKEN` | No | Current Message Central auth token for the configured customer. Keep it in the API environment. |

Test mode requires an explicit `TEST_DATABASE_URL` with a database name ending in `_test`. Its database name must differ from the one in `DATABASE_URL`, and it cannot override the database name through the query string. Use a dedicated test database and role outside the bundled local Compose setup.

Movie discovery is planned to use OMDb with deterministic local fixtures when the key or service is unavailable. Cinema showtimes, pricing and seat layouts will be clearly labelled as simulated. Bookings and inventory will use PostgreSQL.

## Database and migrations

Alembic lives in `apps/api`. The baseline revision (`0001_baseline`) creates only `alembic_version`; business tables arrive with their features.

```bash
cd apps/api
uv run alembic upgrade head
uv run alembic current
uv run alembic history
uv run alembic downgrade base   # only when intentionally resetting a local schema
```

`APP_ENV=test` selects `TEST_DATABASE_URL`, so migrations can be applied to the test database explicitly:

```bash
cd apps/api
APP_ENV=test uv run alembic upgrade head
```

To destroy local database data and reinitialize both databases:

```bash
docker compose down -v
docker compose up -d db
```

## Quality checks

```bash
npm run check
npm run test:api
npm run test:web
npm run build
```

The API database tests use real PostgreSQL. Each run creates a uniquely named schema in the dedicated test database, applies Alembic migrations within it, and removes that schema on teardown. The `db_session` fixture wraps each test in a transaction and rolls it back after the test, including work committed through that fixture. The readiness tests make real connections separately.

Optional browser smoke test:

```bash
cd apps/web
npx playwright install chromium
npm run test:e2e
```

## Authentication

Apply the migrations before starting the API. Create a customer from the web registration form or call `POST /api/auth/register`. Use `POST /api/auth/login` to obtain a 30-minute bearer token and `GET /api/auth/me` to retrieve the current profile. The API checks the current database role for authorization.

To create a new administrator from a trusted terminal, run:

```bash
cd apps/api
uv run python -m scene_api.provision_admin admin@example.com --name "Scene Admin"
```

The command prompts for the password and rejects an existing email. Passwords are hashed with Argon2id. Authentication limits use the shared PostgreSQL counters described below.

The browser stores the bearer token in tab-scoped session storage to restore a session on refresh. Scripts running on the same origin can access it, so production hosting should enforce HTTPS and a restrictive content security policy. Signing out removes the token from the tab. A token copied before sign-out remains valid until expiry.

### Try the reviewer demo

1. Set `DEMO_AUTH_ENABLED=true` in `apps/api/.env`.
2. From the repository root, run `docker compose up -d --wait db`, then `(cd apps/api && uv run alembic upgrade head)`, then `npm run dev`.
3. Open `http://localhost:5173`, choose **Try demo**, and select **Enter demo**. The form supplies demo phone `0000000000` and OTP `000000`. No SMS or personal details are required.
4. Confirm the account is labeled **Demo account**. Refresh to restore the session. Signing out and entering the demo again creates a separate account.

Each demo login creates a fresh customer UUID. That account has no email, password, or verified phone and cannot be an administrator. Scene invalidates demo sessions when the running API has demo mode disabled. Restart after changing the environment flag. The demo uses the same customer authorization as a normal session.

### Test VerifyNow SMS locally

1. Set `MESSAGE_CENTRAL_CUSTOMER_ID` and `MESSAGE_CENTRAL_AUTH_TOKEN` in `apps/api/.env`. Use a current auth token for that customer. Ensure your VerifyNow account permits sending to the Indian number you control.
2. From the repo root, run `docker compose up -d --wait db`, then `(cd apps/api && uv run alembic upgrade head)`, then `npm run dev`.
3. Open `http://localhost:5173`. Enter a ten-digit Indian mobile number beside **+91** and select **Send SMS code** once. Enter the six-digit SMS code in Scene and select **Verify code**.
4. Confirm **Verified phone account** appears. Refresh to check session restoration. **Use email instead** opens the password form.

Scene reserves an SMS request in PostgreSQL before contacting the provider. The 60-second cooldown and caps of three sends per number and ten sends globally apply across API workers. Daily limits reset at midnight IST. A failed or unconfirmed provider send still counts against both limits because it may have been billed. Each challenge allows at most five verification attempts. The backend exchanges the code with VerifyNow and issues a Scene JWT only after the provider confirms the stored number and verification ID. [VerifyNow India API documentation](https://www.messagecentral.com/en-in/product/verify-now/api-india)

Automated tests use provider test doubles and do not send SMS.

## Event catalogue

Apply the local migration and load six simulated events:

```bash
docker compose up -d --wait db
(cd apps/api && uv run alembic upgrade head && uv run python -m scene_api.seed_events)
npm run dev
```

Open `http://localhost:5173`, sign in as a customer or use **Try demo**, then browse **Discover**. Filter by name, venue, city, category, date or price. Open an event to see its description, scheduled time and availability. The seed computes the next weekly occurrence per category in IST and uses its local date in the event code. Rerun the same command to refresh the next seven days. The seed inserts missing event codes without resetting inventory, overwriting edits or reviving archived events. The sample events and venues are fictional. Repeated runs for the same occurrences insert zero rows.

To try event management, provision a local administrator with `(cd apps/api && uv run python -m scene_api.provision_admin admin@example.com --name "Scene Admin")`, sign in using email/password, then open **Admin**. Create an event with a new code and future start time, edit it, add seats, and confirm an archive. Reload to verify persistence.

| Endpoint | Access and behavior |
| --- | --- |
| `POST /api/events` | Admin. Creates an event with all seats initially available. |
| `GET /api/events` | Authenticated. Upcoming events, including sold-out entries. |
| `GET /api/events/search` | Authenticated. Filters include `name`, `venue`, `city`, `category`, `from_date`, `to_date`, `min_price` and `max_price`. |
| `GET /api/events/{id}` | Authenticated. Event detail. Past details are available to admins. |
| `PUT /api/events/{id}` | Admin. Updates supplied metadata fields. |
| `DELETE /api/events/{id}` | Admin. Archives the event and retains its row and code. |
| `POST /api/events/{id}/add-seats` | Admin. Accepts `{"seats": 50}` and adds capacity and available seats together. |

Dates use ISO 8601 timestamps with explicit UTC offsets. Prices use exact decimal rupees and are returned as strings. List responses include `items`, `total`, `limit` and `offset`. Pages sort by start time then event code. Both discovery routes accept admin-only `include_past=true`. Archival retains booking history and returns a conflict for an upcoming event with confirmed bookings.

## Demo bookings

```bash
docker compose up -d --wait db
(cd apps/api && uv run alembic upgrade head && uv run python -m scene_api.seed_events)
npm run dev
```

1. Open `http://localhost:5173` and sign in with email/password or **Try demo** when enabled. Open an upcoming event in **Discover** and note its available seats.
2. Select a quantity and choose **Confirm demo booking**. Check the booking reference and final total. Availability should decrease by the chosen quantity.
3. Open **My Bookings**, select **Cancel booking**, then **Confirm cancellation**. The row remains visible with its original price and a **Cancelled** status. Reopen the event to see its restored availability.
4. For admin checks, sign in as a provisioned administrator and open **Admin**. Use **Add seats** to increase capacity and availability together. Change a ticket price and check the customer's historical total. Archival of an upcoming event with a confirmed booking returns a conflict.

| Endpoint | Behaviour |
| --- | --- |
| `POST /api/events/{id}/book` | Authenticated. Submit `{"tickets": 2}`. Returns 201 with the confirmed booking and server-calculated price. |
| `GET /api/bookings/me` | Authenticated. Returns the caller's confirmed and cancelled bookings, newest first, with event details. Supports `limit` and `offset`. |
| `POST /api/bookings/{id}/cancel` | Owner only. Returns the cancelled booking and restores inventory when the event has yet to start. |

API requests may supply `Idempotency-Key` with 1 to 128 letters, digits, hyphens or underscores. The same user, key, event and quantity return the original reservation, including its current cancelled status. A different event or quantity conflicts. Keys are retained with booking history. Requests without a key create distinct reservations. The web client keeps a pending key and quantity in tab storage under the user and event IDs and offers **Retry booking** after an uncertain response. Reservations are for demonstration and confer no admission rights.

Run the real browser booking suite with `SCENE_BOOKING_E2E=1 npm run test:e2e -w @scene/web`. It starts its own API and web servers and uses a disposable schema in the configured PostgreSQL test database. [Phase 4 verification](docs/phase-4-verification.md)

## Maintenance

Demo accounts can reserve four tickets per request and eight active tickets per account by default. All demo accounts share an event budget of the smaller of 20 tickets and 20% of capacity, rounded down. A demo reservation must leave at least one seat available. Normal customer bookings have no demo quota or expiry. The environment example lists the overrides.

Demo reservations expire after 30 minutes by default. Booking writes reclaim expired seats for their event, and a scheduled maintenance run should also execute `(cd apps/api && uv run python -m scene_api.demo_inventory)` every minute. Cleanup keeps the original record and price and skips events that have started.

Authentication counters use PostgreSQL fixed one-minute windows, shared by all API workers. Limits are ten attempts per client and route, ten failed or successful password attempts per normalized account, and 120 admitted requests per minute globally. Counters use digests and commit independently of authentication outcomes. Schedule `(cd apps/api && uv run python -m scene_api.auth_limits)` every minute to remove old windows. Configure Uvicorn to trust forwarded headers only from the actual proxy addresses, and configure the proxy to replace untrusted client forwarding headers. Without a stable configured JWT secret, development JWTs work only in the process that issued them. Set a shared `JWT_SECRET` before using multiple workers.

The project owner manually verified Message Central SMS delivery and successful OTP sign-in. Automated provider checks use mocks and send no SMS.

## Backend layout

```text
apps/api/
  alembic.ini
  migrations/                 Alembic environment and revisions
  src/scene_api/
    main.py                   App factory, lifespan, middleware/router wiring
    config.py                 Typed Pydantic settings and safety validation
    api/health.py             Liveness and database readiness
    db/base.py                SQLAlchemy declarative base
    db/engine.py              PostgreSQL engine creation
    db/session.py             Session factory and request dependency
    errors.py                 Consistent error responses
    logging.py                Structlog configuration
    middleware.py             Request IDs and request logs
  tests/                      Real PostgreSQL integration tests
```

Callers own transaction boundaries: the session dependency rolls back on exceptions and always closes the session, but write services must commit explicitly. Booking and event mutations use PostgreSQL transactions and row locks.

## Documentation

- [Assessment checklist](docs/requirements.md)
- [Architecture and development order](docs/architecture.md)
- [AI and TDD working rules](AGENTS.md)
- [Development roadmap](ROADMAP.md)

## Screenshots and test report

Add actual screenshots and the final test report after implementing the product. No fabricated results.

## My AI Usage

ChatGPT generated the initial scaffold and assisted with planning. OpenCode with DeepSeek V4.1 Flash implemented the Phase 1 backend foundation. The original implementation reported a test-first workflow. No separate RED or GREEN commits were recorded for Phase 1. The local history was later organized by feature and does not represent the original development sequence.

Codex reviewed Phase 1 and reproduced defects in database isolation, credential handling and error responses. It added failing regression checks before the fixes, then ran the checks again against PostgreSQL. The review was performed in the working tree without commits. Before submission, store complete original assessment conversations in `prompts/` or provide full public share links.
