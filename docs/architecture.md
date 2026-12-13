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
