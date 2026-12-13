# Phase 2 verification

## Development evidence

The first registration test was verified RED before implementation. PostgreSQL applied the baseline and the request returned 404 instead of 201. After the users migration and registration handler landed, the targeted run passed.

| Check observed before implementation | RED result | Verified after implementation |
| --- | --- | --- |
| Password login after registration | 404 instead of 200 | Login returns a bearer token and the profile endpoint returns the registered identity |
| Short production signing key | Expected validation error was absent | Settings reject the short key |
| Repeated login attempts | 401 instead of 429 | The first 10 attempts return 401 and the next returns 429 |
| Accessible login form | Email textbox was absent | The form test and browser checks pass |

Additional tests cover already implemented behavior, including duplicate registration, invalid input, token rejection, role enforcement and administrator provisioning. They are regression coverage. Git commits were created after approval. Their order groups the completed changes by feature and does not represent the original development sequence.

## Final checks

- `npm run check` passed with 43 API tests and two web unit tests. Ruff, Pyright, TypeScript and the Vite production build passed. ESLint reported the existing Fast Refresh warning. Pytest reported the existing TestClient deprecation warning.
- `uv run pytest -q --cov=scene_api` passed with 43 tests and 95% API statement coverage.
- The PostgreSQL suite exercised Alembic upgrade, downgrade and re-upgrade, rollback isolation, concurrent normalized registration and administrator provisioning.
- The repository Playwright suite passed two tests. Its mobile session test mocks API responses.
- Separately, Chromium completed registration, automatic sign-in, session restoration, customer admin denial and sign-out against live Uvicorn and a disposable migrated PostgreSQL schema at widths of 390 and 1440 pixels. Neither viewport had horizontal overflow.

## VerifyNow and reviewer demo

The native OTP verification test failed with 404 before the endpoint existed. The demo backend suite was observed RED with five failures before implementation because the demo endpoints were absent. The demo UI test failed because the **Try demo** button was absent. Subsequent commits group the verified changes by feature. These runs do not imply historical RED commits.

The demo suite uses PostgreSQL and fails if any call reaches the SMS provider. VerifyNow provider responses and browser API calls are mocked in automated tests. The live SMS check remains pending.

The final `npm run check` passed with 57 PostgreSQL-backed API tests and five web unit tests. All four Playwright tests passed. The existing Fast Refresh and TestClient deprecation warnings remain.
