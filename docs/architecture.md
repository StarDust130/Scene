# Architecture — proposed, to refine through TDD

React SPA → FastAPI REST API → PostgreSQL. A modular monolith; no Redis, queues, microservices or real payment gateway.

## Implemented foundation (Phase 1)

- `scene_api.config.Settings` validates typed environment settings with Pydantic Settings. Test mode requires a separate `_test` database; production requires a non-blank JWT secret.
- `scene_api.main.create_app` owns the FastAPI lifespan: create a SQLAlchemy 2 engine and session factory at startup, dispose the engine at shutdown.
- `get_db_session` provides request-scoped sessions, rolls back on exceptions and always closes; write services must commit explicitly to define transaction boundaries.
- Alembic uses the same settings and owns schema changes; the current baseline revision creates only `alembic_version`.
- Request context middleware attaches and logs a validated request ID. Error handlers return one JSON shape for HTTP, validation and unexpected errors without leaking internal messages.
- `/api/health` reports liveness; `/api/health/ready` executes a real `SELECT 1` against PostgreSQL and returns `503` through the standard error shape when unavailable.
- Database tests run against real PostgreSQL. Each run migrates a unique schema in the dedicated test database and drops that schema at teardown. The session fixture rolls back each test's transaction.

## Boundaries to introduce as needed
- Auth: the users migration enforces normalized unique email addresses and customer/admin roles. The API hashes passwords with Argon2id, issues short-lived JWTs and loads the current user and role from PostgreSQL. Phone sign-in uses native forms and Message Central VerifyNow. PostgreSQL reserves every outbound send before the provider call, serializes quota checks across workers, and records provider verification IDs and attempt counts. Verified numbers identify phone-only customers independently of email accounts.
- Events: an authenticated PostgreSQL catalogue with indexed start-time ordering, case-insensitive search, and admin mutations. PostgreSQL stores precise prices and enforces normalized unique codes and bounded inventory. Archival keeps UUIDs and codes reserved. Metadata edits cannot change inventory. Seat additions lock the event row and increase capacity and availability together. Archival rejects upcoming events with confirmed bookings and retains event details for historical reservations. Rescheduling requires no confirmed bookings. Movie screenings can extend the catalogue using the same event identity.
- Bookings: PostgreSQL commits the booking row and availability change together. Every inventory mutation locks the event first. Cancellation then locks and rechecks the booking. A fresh database timestamp determines eligibility after lock acquisition. Restrictive foreign keys protect history, and the booking row preserves the quantity, unit price and total. Existing unavailable inventory stays reserved. [Phase 4 transaction and test details](phase-4-verification.md)
- Movies/cinemas: server-side OMDb metadata, posters, ratings and descriptions, plus venue imports, fixture data and source attribution. Simulated screening schedules, prices and layouts; bookings and inventory remain PostgreSQL-backed.

Use database uniqueness constraints and transactions. Test real competing PostgreSQL transactions. Decide how selected seats and quantity-only bookings share inventory before implementing optional seat selection. Avoid duplicating authoritative availability counters without an invariant that keeps them consistent.

## Intended order
1. Health/configuration and database migration/test harness.
2. Registration, login, authorization.
3. Event CRUD, upcoming list and search.
4. Booking rules, concurrency and cancellation.
5. Mandatory customer/admin screens.
6. Optional movie/cinema discovery and seat maps, OTP, digital tickets.
7. Final test report, screenshots, AI history, deployment and submission.

The Phase 1 foundation is implemented: configuration, PostgreSQL sessions, migrations, logging, errors, request IDs, health/readiness and real PostgreSQL test fixtures. The email/password authentication API and web forms sit on this foundation.

## Hardening

Authentication counters use independent, short PostgreSQL transactions. Keyed booking and demo quota checks take the user row with `FOR NO KEY UPDATE` before the event row. The weaker user lock is compatible with foreign-key key-share locks from ordinary booking inserts. Event mutations and cleanup never acquire a user row lock after locking the event. Key lookup uses the stored event and ticket count as the request fingerprint. Demo expiry and cancellation share the event lock and preserve booking history. See the [hardening report](phase-0-4-hardening.md).

## Phase 5A and 5B web application

React Router keeps customer discovery at `/`, `/search`, `/movies` and `/events`. Search parameters carry submitted filters and pagination. Detail links retain the originating search. The city chooser reads successive 100-row upcoming search pages only while open and stores a city name in local storage. The service's case-insensitive city substring matching still applies. Dates in forms represent India Standard Time. The UI sends explicit offsets, including the full end day for date filters.

The authenticated shell waits for the profile before rendering routes. The admin overview, catalogue and inventory share a separate layout. The editor is lazy-loaded. Server-side role checks remain authoritative. The API client bounds network waits and checks response shapes. Resource reads cancel on dependency changes and ignore superseded results. The checkout uses integer paise for previews, keeps the pending key and quantity in session storage and clears them after a valid result or definitive rejection. History renders the recorded unit and total prices. There are no new production endpoints or database changes.

The live Playwright server migrates and seeds a disposable PostgreSQL schema. Only that test process enables reviewer access and replaces the two Message Central provider functions. The API still reserves attempts and validates the challenge. [Verification and limitations](phase-5ab-verification.md)

## Cinema and inventory extensions

Migration 0011 adds movies keyed by IMDb ID, cinema source identifiers, screen templates, screening snapshots and a daily provider counter. One screening references one event by primary key. The event owns time, price, venue, capacity and available count. Migration 0012 adds screening seats, a booking request mode and allocation history. The migration locks existing inventory, assigns seats to outstanding confirmations and rejects inconsistent counts. Migration 0013 adds the default-false demonstration block flag. Older screenings receive no synthetic occupancy. Downgrades that would lose allocation or blocked inventory are guarded.

The maintenance commands and administrator routes share the catalogue service. Schedule writers acquire a PostgreSQL advisory transaction lock before comparing active intervals, including the 25-minute turnaround. Local dates and slots are in Asia/Kolkata. Database instants use timezone-aware columns. The occurrence key combines the screen UUID and local start. Archived keys stay consumed. Layout edits apply only to future creations. A price update or archive takes the event lock. Provider fetching runs outside the scheduling lock and commits its daily allowance before outbound I/O.

For keyed or reviewer bookings, lock the user first, then the relevant event, then mutate bookings and seat allocations. Ordinary unkeyed bookings start at the event. Cancellation and cleanup start at the event and never lock users afterwards. Cleanup visits events in UUID order with a transaction per event. A screening has exactly capacity seat rows. Its available count plus active allocations plus blocked seats equals capacity. General events omit the blocked and allocation tables and use the sum of confirmed quantities. A partial unique index guards active seats and composite foreign keys keep bookings and seats on the same event. Changes commit together or roll back together.

Explicit requests compare the unordered seat ID set on replay. Auto requests compare the event, ticket count and request mode. Replays return the existing booking even after cancellation or a price change. Expected price is a precondition for new purchases only. Automatic assignment takes the first consecutive run within one row and aisle block, then falls back to the first available seats in row and number order. Release timestamps retain historical labels. Screenings reject arbitrary capacity changes and non-price event edits. Replace an unused show through the screen editor and scheduler.

The web app loads persisted metadata, with local search and filters for films and server pagination for events. The region query locks discovery to Bengaluru when the season exists. Legacy fixtures retain multi-city testing. Coordinates stay in component memory. There is no reservation before the server commits. The retry record includes the idempotency key, selected seats, quantity and price expectation. A network error keeps the attempt. A conflict refreshes live availability and requires review.
