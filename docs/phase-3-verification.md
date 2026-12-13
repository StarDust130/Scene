# Phase 3 verification

## Observed test-first checks

| Behaviour | RED observed | GREEN observed |
| --- | --- | --- |
| Event creation, discovery, updates, archival, seats and contention | 12 integration cases failed with missing event routes | All event API tests passed against PostgreSQL |
| Simulated seed | Seed module was absent | Six cities inserted, repeat run inserted zero rows |
| Customer and admin screens | Two browser tests could not find the catalogue or admin controls | Both workflows passed |
| Timestamp validation | A numeric epoch was accepted as a start time | Numeric inputs return 422 and ISO timestamps serialize in UTC |
| Category search | Mixed-case category returned 422 | Mixed-case category returns the correct events |

These checks were observed in the working tree before implementation. The later feature commits organize the completed work and do not represent historical RED commits.

## Results

- `npm run check` passed with 71 API tests and five web unit tests. Ruff, Pyright, ESLint, TypeScript and the production build completed. Existing warnings came from React Fast Refresh and Starlette TestClient.
- The isolated PostgreSQL suite passed migration upgrade and downgrade, authorization, duplicate code rejection under contention, concurrent seat additions, rollback and database constraint checks. API statement coverage measured 94% overall, 95% in the event route module and 98% in event schemas.
- `npm run test:e2e -w @scene/web` passed all six browser tests. The customer and admin event tests use mocked HTTP responses.
- Live Chromium checks used the running web and API with PostgreSQL. Demo sign-in, city filtering and event details passed at widths of 390 and 1440 pixels with no horizontal overflow. A separate disposable PostgreSQL schema verified admin email login, event creation, edit, seat addition, reload and archive through the browser.
- The development database reached Alembic revision `0006_events`. `alembic check` found no missing schema changes. The seed command inserted six rows on the first run and zero on the second.

## Scope limits

The seed uses fictional events and venues. External movie data and booking are later phases. The archive operation retains the event row. Booking history does not exist yet, so protection of linked booking records still requires Phase 4 integration tests.
