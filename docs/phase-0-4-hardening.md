# Phase 0–4 hardening

## Findings and observed development

| Finding | Cause and change | Observed evidence and commits |
| --- | --- | --- |
| Disposable demo accounts could drain shared seats | Account identity alone cannot limit anonymous visitors. Demo reservations now use both user and shared event budgets. The event budget is the smaller of the absolute cap and the floored percentage of capacity. Each demo booking must leave a seat free. Capacity below five allows no demo seats at the default 20%. | The shared-budget test accepted an extra demo booking before implementation. It passed afterward. PostgreSQL also verified cross-event per-user contention, concurrent cleanup and cancellation, competition with normal bookings, and cleanup rollback. RED `f5b3f1f`, GREEN `389862a`, expanded checks `35e0128`. |
| Expired demo seats could remain unavailable | Bookings now store an expiry and cancellation reason. Expiration changes confirmed bookings to cancelled and restores inventory under the event lock. The command commits each event independently. Writes to book an event also attempt recovery in their transaction. | Expiration restores the original quantity once. Normal reservations have no expiry. Cleanup skips events that have begun. Trigger-based failure checks verify rollback. |
| Seed codes prevented renewal | Each category has a weekly occurrence at 19:00 IST and the code includes that occurrence's local date. PostgreSQL conflict handling skips existing codes. | The new seed test initially failed because the command had no clock input for renewal. Green tests verified idempotency, the calendar boundary, archived inventory preservation and concurrent seed execution. RED `497d8ab`, GREEN `6dbb1da`, expanded checks `35e0128`. |
| Workers could reset or bypass failed-login budgets | PostgreSQL atomic upserts replace process-local counters. There are per-client route, global, and normalized email buckets. Digests are stored instead of raw account identifiers. Short independent transactions persist rejected credential attempts. The limiter uses the ASGI client address. | The second API instance initially accepted an eleventh failed login. The shared budget and spoofed forwarding header test passed after the change. Concurrent requests hit the same budget, and cleanup removes old windows repeatedly. RED `b43c2c3`, GREEN `0ac5c33`, expanded checks `35e0128`. |
| Retried requests could double-book | A nullable user-scoped key lives on the booking. Stored event and quantity provide the fingerprint. Keyed requests and demo quota checks lock the user before the event. Same-key replays return the existing booking and its current status. The browser retains a pending attempt per tab, user and event. | Concurrent retries initially returned two booking IDs. Browser recovery initially lacked a retry control, and cancelled replays displayed a confirmation. All three regressions passed after their fixes. RED/GREEN pairs `f37258e` / `7e3ea23`, `4a4fac1` / `e02e898`, `7e37141` / `d982580`. |
| CI omitted browser coverage | The PostgreSQL job now installs Chromium, runs both browser suites, and uploads diagnostics on failure. | Local browser runs passed. GitHub execution is pending. Workflow commit `ceb01bf`. |

## Transaction and operational boundaries

The user lock is PostgreSQL `FOR NO KEY UPDATE`, which remains compatible with the foreign-key locks taken by ordinary booking insertion. Event writers take the event lock before touching existing bookings. Cancellation and expiration run inside that protocol, and failed writes roll back. The request body for booking remains `{"tickets": 2}`. Unkeyed requests still create independent bookings. Keyed requests retain their keys for the lifetime of the booking record.

New migrations are `0008_booking_keys`, `0009_demo_expiration`, and `0010_auth_limits`. Legacy demo bookings use their booking timestamp plus 30 minutes as expiry, and old cancellations are labeled as user cancellations. Backfill preserves quantities, price snapshots and inventory. Former seed codes remain valid and can coexist with the first weekly occurrences.

Daily SMS sending caps and challenge limits remain in force. The owner manually verified real Message Central delivery and sign-in. Automated tests use provider doubles and send no real SMS.

Quota windows are fixed minutes, so traffic can straddle a boundary. The per-account budget may temporarily slow legitimate users targeted by repeated failed attempts. Run both cleanup commands every minute through the deployment scheduler. Bookings near their event start may pass the nominal demo TTL without releasing seats if the event has already begun. A rejected booking rolls back any opportunistic cleanup within that request. Availability displayed in a read-only catalogue can therefore lag until a successful mutation or scheduled sweep.

Earlier phases retain their original commit history. The new workflow records executed RED tests before implementation. Original AI conversations and final submission materials remain pending for Phase 6.

## Final verification

- `npm run check` passed. This included 122 PostgreSQL-backed API tests, 5 frontend unit tests, Ruff lint and formatting, Pyright, ESLint, TypeScript checks and the production build. The API suite emitted a Starlette TestClient deprecation warning.
- Playwright passed 13 standard tests and 2 live PostgreSQL browser journeys at mobile and desktop widths.
- The critical contention selection passed all 17 tests in three consecutive runs using PostgreSQL.
- A fresh PostgreSQL database migrated to head, and the existing Phase 4 database upgraded from `0007_bookings` to `0010_auth_limits`. Alembic reported no metadata drift on either database.
- The browser CI workflow awaits its first GitHub run.

## Reproduction commands

```bash
docker compose up -d --wait db
(cd apps/api && uv run alembic upgrade head && uv run alembic check)
(cd apps/api && uv run python -m scene_api.seed_events)
npm run dev
```

Enable `DEMO_AUTH_ENABLED=true` in the API environment for reviewer sign-in. Reserve a limited quantity in the demo and view its expiry in the confirmation. Use a normal account to verify regular booking. Refresh during an interrupted reservation and use **Retry booking**. Check **My Bookings** for the resulting single reservation.

```bash
(cd apps/api && uv run python -m scene_api.demo_inventory)
(cd apps/api && uv run python -m scene_api.auth_limits)
(cd apps/api && uv run pytest -q tests/test_bookings.py tests/test_registration.py -k 'concurrency or concurrent_shared')
npm run check
npm run test:e2e -w @scene/web
SCENE_BOOKING_E2E=1 npm run test:e2e -w @scene/web
```
