# Scene test report

**Report date:** 13 December 2026 (IST)
**Tested commit:** `5cafe53` (code); documentation, Procfile and Vercel configuration were added afterward and do not change application behaviour.
**GitHub Actions:** [Quality checks run 49129801596](https://github.com/StarDust130/Scene/actions/runs/49129801596) — success on `5cafe53`.

## Environment

| Item | Value |
| --- | --- |
| OS | Arch Linux, kernel 7.3.5 |
| Node.js | v26.13.1 |
| npm | 12.2.3 |
| Python | 3.12.14 |
| uv | 0.13.9 |
| PostgreSQL | 17.12 (Alpine, Docker Compose, loopback port 5433) |
| Browser | Playwright Chromium 160.0.8195.19 |
| Database | Local `scene` / `scene_test`; fresh-install databases `scene_fresh` / `scene_fresh_test` |

The repository requires Node.js 22.12+ and Python 3.12.x. The local run used newer Node than the recommended 24 LTS; GitHub Actions independently passed.

## Required command results

| Command | Result |
| --- | --- |
| `npm run check` | Passed: build, ESLint (0 errors, 1 warning), 11 web tests, Ruff format/lint, Pyright (0 errors), 153 API tests. |
| `npm run test:api` | **153 passed**, 1 warning, 48.0 s. |
| `npm run test:web` | **3 files, 11 tests passed**, 1.65 s. |
| `npm run build` | Passed; Vite production bundle generated. |
| `npm run test:e2e -w @scene/web` | **20 passed**, 11.2 s, mocked API suite. |
| `SCENE_BOOKING_E2E=1 npm run test:e2e -w @scene/web` | **10 passed**, 55.1 s, live API + PostgreSQL disposable schema. |

## Repeated PostgreSQL contention checks

Command: `uv run pytest -q -k concurrency`, run three times.

| Run | Result | Duration |
| --- | --- | --- |
| 1 | 23 passed, 130 deselected | 7.36 s |
| 2 | 23 passed, 130 deselected | 8.59 s |
| 3 | 23 passed, 130 deselected | 8.69 s |

These cover last-seat contention, concurrent cancellation, inventory mutation, admin mutation, archival, duplicate creation/registration, seat allocation, demo cleanup and request timing.

## Migrations and metadata

```text
uv run alembic current           -> 0013 (head)
uv run alembic upgrade head      -> no pending revisions
uv run alembic check             -> No new upgrade operations detected.
uv run pytest tests/test_booking_migration.py -> 1 passed
```

The Alembic revision chain is `0001_baseline` through `0013_blocks`; `alembic check` found no model/schema drift. The booking migration test passed.

## Coverage

```text
uv run pytest -q --cov=scene_api --cov-report=term
153 passed, 1 warning in 48.09s
TOTAL 1843 statements, 182 missed, 90%
```

Highest-risk paths are near or at full coverage: bookings 100%, booking service 99%, seats 96%, registration/auth 98%, catalogue 91%. Import/provider modules are lower because network-backed paths are exercised with test doubles or are optional.

## Fresh-install verification

A detached worktree at `/tmp/opencode/scene-fresh` was created from `5cafe53` and installed without reusing the existing checkout:

1. `bash setup.sh` completed `npm ci` from the committed lockfile and `uv sync --locked` from `apps/api/uv.lock`.
2. A disposable Supabase-style local PostgreSQL database pair was created; the ignored env file pointed at `scene_fresh` and `scene_fresh_test`.
3. `uv run alembic upgrade head` applied all 13 revisions.
4. General and seasonal seeding completed:
   - `scene_api.seed_events`: inserted 6 simulated events.
   - `scene_api.cinema_import season`: seeded the curated season.
   - `scene_api.cinema_import omdb`: printed `OMDb is not configured` and exited successfully (optional enrichment).
   - `scene_api.cinema_import generate`: created 1,008 screenings.
5. Counts after seeding: events 1,023; cinemas 18; screens 36; movies 12; screenings 1,008; screening seats 82,992.
6. Re-running `seed_events` and `cinema_import generate` inserted **0** events and **0** screenings; all counts were unchanged, confirming repeatable seeds.
7. Two administrators were provisioned; the database showed both with role `admin`.
8. A live server against the seeded database returned ready health, accepted admin analytics (200), demo login (200), demo profile/search (200) and a quantity booking (201). Cancellation and exact inventory restoration are covered by the live E2E and API suites.
9. `npm run check` in the fresh worktree passed: 153 API tests, 11 web tests, build, lint and type checks.
10. `SCENE_BOOKING_E2E=1 npm run test:e2e -w @scene/web` in the fresh worktree: **10 passed**.

## Production configuration and CORS

A production `Settings` object with `APP_ENV=production`, a 64-character random JWT secret and an explicit Vercel origin started successfully. An `OPTIONS /api/events` preflight from that origin returned `200` with `access-control-allow-origin: https://scene-example.vercel.app`; an unlisted origin returned no allow-origin header. Production requires `JWT_SECRET`, and the configuration rejects short or low-diversity secrets.

`apps/api/Procfile` runs `python -m alembic upgrade head` in the release phase and starts Uvicorn on `$PORT`. The root `vercel.json` builds the Vite workspace, publishes `apps/web/dist`, and rewrites unknown paths to `index.html` only after filesystem routes. Deployment steps are in [deployment.md](deployment.md).

No live Vercel/Heroku/Supabase deployment was performed because it requires owner accounts and approval. Those steps remain manual and account-dependent.

## Security review

- **Secret history:** all 107 commits reachable at the tested revision were scanned for AWS, GitHub, OpenAI, Slack, Google, private-key, JWT and assigned-secret patterns. No real credential was found. Every historical `.env` is an example file with empty secret values; no `.env` file was committed.
- **Local credentials:** the PostgreSQL user/password in `compose.yaml` and `.env.example` are explicitly local-only, bound to loopback port 5433. They are not production credentials.
- **Authentication:** Argon2id password hashes, 30-minute signed JWTs, issuer/audience checks, current database role checks for admin actions, and shared PostgreSQL authentication limits.
- **Registration:** public registration cannot assign a role. Demo accounts are isolated, have no email/password/phone, cannot be admins, and are disabled by default.
- **Authorization:** booking/cancellation ownership is enforced server-side; admin routes use a database-role dependency, not a token claim.
- **Data integrity:** PostgreSQL transactions, row locks, uniqueness constraints, inventory checks and idempotency keys guard bookings and seat allocation. Price totals are snapshotted.
- **Secrets in output:** no database, JWT, OMDb or Message Central credentials were printed in reports, screenshots or commits.
- **Rotation:** no exposed credential requires rotation. If the local Compose password is reused anywhere outside local development, rotate it there.

A formal third-party penetration test, WAF review and dependency CVE audit were not performed. Browser tokens live in tab-scoped `sessionStorage`; production must enforce HTTPS and a restrictive CSP. SMS delivery is optional and provider-backed; automated tests use mocks.

## Accessibility and responsive checks

The Playwright suites exercise mobile (390 px) and desktop (1440 px) layouts, keyboard retry, labelled forms and dialogs, visible focusable controls, loading/error/empty states, and touch-sized actions. This is not a formal WCAG 2.2 audit; no dedicated screen-reader or automated axe run was performed.

## Screenshots

Real local screenshots are retained under:

- `docs/screenshots/phase-5ab/` — discovery, authentication, booking and admin.
- `docs/screenshots/phase-5cd/` — film detail, showtimes, seat selection, checkout and admin operations.
- `docs/screenshots/phase-5e/` — analytics, digital ticket and cancellation states.

README references point to existing files. Redundant variants were retained rather than deleted, because the remaining files are small and provide review evidence.

## Warnings and known limitations

- One ESLint warning remains in the generated shadcn-style button component (`react-refresh/only-export-components`); it is not a functional error.
- Starlette reports an `httpx`/`TestClient` deprecation warning; tests pass.
- jsdom reports `Window's scrollTo() not implemented` in one web test; this is a test-environment warning.
- Negative E2E cases intentionally log failed requests and console errors.
- OMDb enrichment and Message Central SMS require provider credentials. Without them, OMDb is skipped and phone login reports unavailable; email/password and demo flows remain usable.
- No real payment, ticket sale, admission or live cinema availability is provided. Screenings, prices, seat maps and inventory are simulated and labelled.
- Deployment verification is pending owner accounts. The assessment form was not submitted without approval.
