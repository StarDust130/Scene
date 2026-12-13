# Phase 4 verification

## Inventory and transaction design

Available seats remain the authoritative counter. For an event, unavailable baseline seats equal capacity minus availability immediately before any Scene bookings. Confirmed bookings reduce availability and cancellation adds back the booking's original quantity. The invariant is capacity = available seats + baseline unavailable seats + confirmed ticket quantity. Admin seat additions increase capacity and availability by the same amount. The migration leaves existing availability intact, including events that already have no available seats.

The authenticated request's SQLAlchemy session may already have a transaction from the user query. Mutations use that transaction with one explicit commit. PostgreSQL locks the event row first for all inventory and scheduling mutations. Cancellation reads the immutable event reference, locks the event, then locks and rechecks the booking. Locked reads refresh existing ORM values. PostgreSQL's wall clock is read after the locks, so waiting for a lock cannot make a request eligible once the event begins.

The booking row stores an exact unit price and total from the event at confirmation. Cancellation changes status and cancellation time only. Event archival leaves the row and its foreign keys intact. Archival is blocked while the event is upcoming and has confirmed bookings. Start times cannot change while any confirmed booking exists. Metadata and price edits preserve historical snapshots. Inventory changes are allowed through add-seats only. The seed inserts missing codes without updating existing inventory.

## API and database contracts

| Route | Result |
| --- | --- |
| `POST /api/events/{id}/book` | Accepts only `{"tickets": 2}` with a strict positive integer. Returns 201 after commit. Missing or archived events return 404. A started event or insufficient inventory returns 409. |
| `GET /api/bookings/me` | Returns only the caller's records with event details, newest first by booking timestamp and ID. Accepts `limit` and `offset`. Archived and past events remain visible. |
| `POST /api/bookings/{id}/cancel` | Returns 200 to the owner after commit. A missing booking or one owned by another user returns 404. An already cancelled booking or a started event returns 409. |
| `POST /api/events/{id}/add-seats` | Continues to accept `{"seats": 50}` and increases capacity and availability in a single transaction. |

Migration `0007_bookings` adds UUID-based records, restrictive foreign keys to users and events, and indexes for user history and event status lookup. Database checks enforce bounded ticket counts, nonnegative exact prices, total = unit price × tickets, and consistency of status and cancellation time. The confirmed-to-cancelled transition restores exactly the recorded quantity and preserves the original record. Downgrade refuses to remove populated booking history.

## Observed RED and GREEN runs

| Command | RED observed | GREEN observed |
| --- | --- | --- |
| `cd apps/api && uv run pytest -q tests/test_bookings.py` | 24 failed before implementation. The first booking request returned 404 where 201 was expected, and the booking table was absent. | The first full booking suite passed all 36 cases after implementation. Two later clock-equality regression cases also passed in the final run. |
| `cd apps/api && uv run pytest -q tests/test_bookings.py -k concurrency` | 12 failed before the booking paths existed. Two simultaneous requests for the last seat returned 404 instead of one 201 and one 409. | All 12 contention cases passed on each of three separate runs. |
| `npm run test:e2e -w @scene/web -- bookings.spec.ts` | All four cases failed before the booking and history controls existed. | All four cases passed after the UI was connected to the API contract. |

## Final checks

- `npm run check` passed with 109 API tests and five web unit tests. Ruff, Pyright, ESLint, TypeScript and the Vite production build passed. Existing Fast Refresh and Starlette TestClient deprecation warnings remain.
- `npm run test:e2e -w @scene/web` passed all 10 browser tests, including four booking scenarios with controlled HTTP responses.
- `SCENE_BOOKING_E2E=1 npm run test:e2e -w @scene/web` passed two live Chromium runs at 390 and 1440 pixels. Each run used a fresh customer and event in a disposable migrated PostgreSQL schema and checked authentication, discovery, quantity, booking, the saved price after an admin price change, account isolation, cancellation, and restored availability. These runs used email/password.
- The local upgrade from `0006_events` to `0007_bookings` preserved the capacity and availability of all six existing events. The full migration chain also applied to a new empty PostgreSQL database. Alembic reported no metadata drift for either database.
- The repeated contention suite used independent HTTP requests and PostgreSQL connections. It checked 1-of-2 and 10-of-20 successes, varied quantities, duplicate cancellation, booking and cancellation, concurrent add-seats operations, price and capacity edits, archival, and booking and cancellation both waiting past the start time. Lock-wait cases observed blocking using `pg_blocking_pids` and waited against the database clock. Separate equality tests fixed the clock exactly at the event start.
- Rollback tests used PostgreSQL triggers to force booking insertion, event inventory, and cancellation status write failures. Independent queries confirmed that failed requests left booking records and seat counts unchanged.

## Final audit

Reviewed the original [Incubyte assessment](https://drive.google.com/file/d/1x8nSpj2sd33phGl0xCqrxhf4jz1_SXQr/view). The authenticated booking, history, cancellation, and admin seat-addition routes match the contract, including the `tickets` and `seats` request fields. Added the required Book control to each catalogue card. The browser regression failed before that control existed and passed after the change.

The downgrade check initially ran before taking its table lock. In a disposable schema, a concurrent writer committed a booking and the downgrade succeeded when the regression expected a database error. The migration now locks the table before checking for rows, and the regression confirms that the migration aborts while the booking and inventory remain intact.

Audit regressions also confirmed exact pricing at the highest accepted price and quantity, capacity overflow rejection, and refresh of cached event inventory, price, and booking status on locked reads. The last-seat test observed two distinct PostgreSQL backend processes blocked on the event before releasing the row and checking the committed result.

The final audit run passed 113 API tests, five web unit tests, 11 standard Playwright tests, and two live PostgreSQL browser tests. The 13 contention cases passed in each of three separate PostgreSQL runs. Feature commits organize completed changes and preserve this observed evidence.

## Manual verification

Run `docker compose up -d --wait db` from the repository root. Apply the migration and seed with `(cd apps/api && uv run alembic upgrade head && uv run python -m scene_api.seed_events)`, then start `npm run dev`. Open `http://localhost:5173`. Sign in, book an upcoming event, check the confirmed row in **My Bookings**, cancel it, and reopen the event to check availability. In the admin workspace, test **Add seats**, a price change, and archival before and after cancelling an upcoming booking.

Separate successful booking requests represent separate reservations. After an ambiguous network failure, check booking history before retrying. This phase uses quantity inventory and demonstration bookings.
