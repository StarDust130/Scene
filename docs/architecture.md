# Architecture — proposed, to refine through TDD

React SPA → FastAPI REST API → PostgreSQL. A modular monolith; no Redis, queues, microservices or real payment gateway.

## Boundaries to introduce as needed
- Auth: users, password hashing, signed JWT, role enforcement.
- Events: catalogue, admin mutations and search. Every bookable movie screening is an event or has a one-to-one event identity.
- Bookings: inventory updates, immutable booking-time price, ownership and cancellation. One authoritative inventory model; both seat-selection and quantity APIs must update it atomically.
- Movies/cinemas: external metadata and venue imports, with fixture data and source attribution. Simulated screening schedule and layouts.

Use database uniqueness constraints and transactions. Test real competing PostgreSQL transactions. Decide how selected seats and quantity-only bookings share inventory before implementing optional seat selection. Avoid duplicating authoritative availability counters without an invariant that keeps them consistent.

## Intended order
1. Health/configuration and database migration/test harness.
2. Registration, login, authorization.
3. Event CRUD, upcoming list and search.
4. Booking rules, concurrency and cancellation.
5. Mandatory customer/admin screens.
6. Optional movie/cinema discovery and seat maps, OTP, digital tickets.
7. Final test report, screenshots, AI history, deployment and submission.

No business features are implemented by this initial scaffold. The existing smoke tests only check that the infrastructure runs.
