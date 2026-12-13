# Phase 5D · Assigned seats and product review

13 December 2026 · PostgreSQL 17, FastAPI, React and Chromium

## Transactional behaviour

See [architecture](architecture.md) for the schema, lock order, automatic grouping, replay and cancellation protocol. The existing booking POST accepts `{"tickets":2}`. A customer choosing seats adds a `seat_ids` array from the event's seating object and may submit a decimal-string `expected_price`. Send one Idempotency-Key per attempt. A lost response can be retried with the same key, event, quantity and seat set. A different seat or request mode under the same key conflicts. Quantity-only requests may be split between groups if there is no contiguous run. A selection is local until confirmation. There are no temporary seat holds.

For a newly generated seasonal show, a stable UUID selects a 12, 14, 18, 27, 29, 35 or 85 percent closure target rounded down. A seeded sample excludes the first six positions. The blocked state persists on physical seat rows and never creates a booking. Manual and pre-existing shows keep their own inventory. Both allocation paths exclude blocked positions. The UI combines active allocations and closures as unavailable. Administrators see reserved tickets and simulated closures separately.

An audit grouped physical seats by event and left-joined active allocations. Across 932 new screenings, 76,608 positions equalled 53,922 available plus 22,686 blocked and zero outstanding reservations after the local reviewer cancellation. Zero groups differed from capacity or the available count. No active screening overlapped the preceding screening plus turnaround in the same auditorium.

## Observed verification

- The first nine seat cases failed because the seating response was missing. Two subsequently exposed empty historical labels. Materializing the query before the history lookup resolved both. Explicit null selection initially created a booking and now fails validation.
- The live two-customer test first lacked a row A control. It now exercises keyboard selection, conflict, partial retention, price change, committed response loss, reload, exact replay, cancellation and sellout. Network failures in that journey and the quantity retry test are intentional.
- The first season test failed at the absent admin aggregate endpoint. Later tests caught ignored history sections, missing reserved counts, missing local credits and absent weekend fixtures. The first admin login journey lacked the dedicated control. A follow-up browser run caught a repeated admin redirect on customer navigation.
- A concurrent backend and live-browser run yielded 149 passes and one failure. PostgreSQL logged a lock timeout on the single global scheduler advisory key shared by isolated schemas. The lock now pairs the application namespace with the screening relation OID. The targeted season test passed again without changing its timeout.
- The standard suite passed 20 tests. The screenshot-enabled live suite passed ten, including credential login, provider-stubbed OTP, opt-in demo, customer and admin journeys, geolocation, cancellation and inventory changes. SMS and OMDb are stubbed in automated browser tests. Independent PostgreSQL contention tests passed 24 selected cases in each of three consecutive runs. This includes competing explicit and automatic allocations, replay, cancellation and expiry. Other tests cover failures between inventory, booking and allocation writes and database constraint violations.
- Alembic upgraded the development database through 0011, 0012 and 0013. The browser fixture applied migrations from an empty schema. Alembic check reported no pending metadata operations. No destructive downgrade was run on the development database.

## Review in a browser

Run the [startup commands](phase-5c-verification.md). At localhost port 5173, sign in with a registered customer or enter the explicitly enabled demo. Try location with and without permission, then search for a movie and open its date strip. Compare cinema results by language, price and time. Select seats in two sessions and confirm the same seat. Only the winner should have a booking. Reopen My Bookings and inspect the full reference. Change the screening price as an administrator and confirm history still shows the original total. Cancel, reopen the map and verify the same seats return. Compare this with the numeric ticket stepper for an ordinary event. Confirm that adding seats works for an ordinary event and fails for a screening. The admin must use a different template and create a replacement screening. Confirmed future reservations prevent archive.

The [screenshot directory](screenshots/phase-5cd/) includes 390 and 1440 pixel views. Local customer screenshots used the enriched development catalogue. Isolated browser captures include the legacy test film, offline player and pre-import overview. These reflect test states. Chromium was exercised at 320, 360, 390, 430, 768, 1024, 1280, 1440 and 1920 pixels across journeys. The review caught duplicate movie search controls, seat map overlap, excess vertical space at checkout and cramped narrow layouts. The second pass separated film search, bounded the scrollable map and compacted mobile checkout. Seat maps and horizontal collections scroll inside their containers. The checks do not establish physical-device or assistive-technology compatibility.

| Surface | Mobile | Desktop |
| --- | --- | --- |
| Phone | [390px](screenshots/phase-5cd/phone-390.jpg) | [1440px](screenshots/phase-5cd/phone-1440.jpg) |
| Admin login | [390px](screenshots/phase-5cd/admin-login-390.jpg) | [1440px](screenshots/phase-5cd/admin-login-1440.jpg) |
| Home | [390px](screenshots/phase-5cd/home-390.jpg) | [1440px](screenshots/phase-5cd/home-1440.jpg) |
| Movies | [390px](screenshots/phase-5cd/movies-390.jpg) | [1440px](screenshots/phase-5cd/movies-1440.jpg) |
| Film | [390px](screenshots/phase-5cd/film-390.jpg) | [1440px](screenshots/phase-5cd/film-1440.jpg) |
| Trailer | [390px](screenshots/phase-5cd/trailer-390.jpg) | [1440px](screenshots/phase-5cd/trailer-1440.jpg) |
| Times | [390px](screenshots/phase-5cd/times-390.jpg) | [1440px](screenshots/phase-5cd/times-1440.jpg) |
| Seats | [390px](screenshots/phase-5cd/seats-390.jpg) | [1440px](screenshots/phase-5cd/seats-1440.jpg) |
| Checkout | [390px](screenshots/phase-5cd/checkout-390.jpg) | [1440px](screenshots/phase-5cd/checkout-1440.jpg) |
| Conflict | [390px](screenshots/phase-5cd/conflict-390.jpg) | [1440px](screenshots/phase-5cd/conflict-1440.jpg) |
| Receipt | [390px](screenshots/phase-5cd/receipt-390.jpg) | [1440px](screenshots/phase-5cd/receipt-1440.jpg) |
| Ticket | [390px](screenshots/phase-5cd/ticket-390.jpg) | [1440px](screenshots/phase-5cd/ticket-1440.jpg) |
| Events | [390px](screenshots/phase-5cd/events-390.jpg) | [1440px](screenshots/phase-5cd/events-1440.jpg) |
| Event | [390px](screenshots/phase-5cd/event-390.jpg) | [1440px](screenshots/phase-5cd/event-1440.jpg) |
| Overview | [390px](screenshots/phase-5cd/overview-390.jpg) | [1440px](screenshots/phase-5cd/overview-1440.jpg) |
| Admin | [390px](screenshots/phase-5cd/admin-390.jpg) | [1440px](screenshots/phase-5cd/admin-1440.jpg) |
| Inventory | [390px](screenshots/phase-5cd/inventory-390.jpg) | [1440px](screenshots/phase-5cd/inventory-1440.jpg) |
| Films admin | [390px](screenshots/phase-5cd/films-admin-390.jpg) | [1440px](screenshots/phase-5cd/films-admin-1440.jpg) |
| Venues admin | [390px](screenshots/phase-5cd/venues-admin-390.jpg) | [1440px](screenshots/phase-5cd/venues-admin-1440.jpg) |
| Layout | [390px](screenshots/phase-5cd/layout-390.jpg) | [1440px](screenshots/phase-5cd/layout-1440.jpg) |
| Schedule | [390px](screenshots/phase-5cd/schedule-390.jpg) | [1440px](screenshots/phase-5cd/schedule-1440.jpg) |

## Final checks and review boundaries

After scoping the scheduler lock, the concurrent rerun of `npm run check` and the PostgreSQL browser suite passed. The checks included 150 backend tests, nine web unit tests, TypeScript, Vite production build, ESLint, Ruff lint and format, and Pyright. Remaining diagnostics include a React Fast Refresh export warning in the shared button component, jsdom's scrollTo notice and a Starlette TestClient deprecation warning. The intentional dropped-response journeys log network errors.

```bash
npm run check
npm run test:e2e -w @scene/web
SCENE_BOOKING_E2E=1 npm run test:e2e -w @scene/web
(cd apps/api && uv run alembic current && uv run alembic check)
(
  cd apps/api
  for pass in 1 2 3; do
    uv run pytest -q tests/test_bookings.py tests/test_registration.py tests/test_seats.py -k 'concurrency or concurrent_shared'
  done
)
```

For screenshot capture, set SCENE_REVIEW to a temporary directory for the live suite. Use only demo identities. The separate local catalogue review used the development browser, created a temporary reviewer reservation, opened its ticket and cancelled it.

Suggested review order is provider normalization and season data, persistence and schedule creation, catalogue discovery, seat schema and allocation, checkout recovery and booking history, admin operations, then responsive styling and evidence. No staging, new commits or history edits were performed for this refinement. The earlier work remains in place. Original session exports remain pending for Phase 6.
