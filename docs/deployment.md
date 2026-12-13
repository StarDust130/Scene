# Deployment

Scene is a split deployment: a static Vite frontend on Vercel and a FastAPI API on Heroku, backed by a managed PostgreSQL database on Supabase. The checked-in configuration is minimal and contains no credentials.

> These steps require your own Vercel, Heroku and Supabase accounts. No purchase or upgrade is required by this repository. Heroku dynos and some Supabase resources may be account- or billing-dependent. Do not run the destructive local reset commands against a deployed database.

## 1. Supabase PostgreSQL

1. Create a Supabase project in a region close to the API users.
2. Open **Connect** and copy the **Session pooler** connection string. Use the pooler host for IPv4 compatibility; keep port `5432` for migrations and the API.
3. Convert the URL to the SQLAlchemy psycopg form and require TLS:

   ```text
   postgresql+psycopg://postgres.<project-ref>:<url-encoded-password>@aws-0-<region>.pooler.supabase.com:5432/postgres?sslmode=require
   ```

   Use the exact host and database shown by Supabase. URL-encode special characters in the password. Do not commit this URL.
4. Keep a separate database or schema for tests outside production. Never point `TEST_DATABASE_URL` at the production database.

Supabase's SQL editor is not needed: Alembic creates the schema during the Heroku release phase.

## 2. Heroku API

The API app root is `apps/api`. It contains `Procfile`, `requirements.txt`, `.python-version`, Alembic migrations and the `scene_api` package. Deploy that subtree so Heroku sees the API files at its root.

```bash
# One-time: create the app and point a remote at it.
heroku create <heroku-api-app>
heroku buildpacks:set heroku/python --app <heroku-api-app>
heroku git:remote --app <heroku-api-app> --remote heroku-api

# One-time: production configuration. Use the exact Vercel origin.
heroku config:set --app <heroku-api-app> \
  APP_ENV=production \
  DATABASE_URL='postgresql+psycopg://...sslmode=require' \
  JWT_SECRET="$(openssl rand -hex 32)" \
  CORS_ORIGINS='["https://<vercel-project>.vercel.app"]' \
  DEMO_AUTH_ENABLED=false

# Deploy the API subtree. The Procfile release phase runs migrations first.
git subtree push --prefix apps/api heroku-api main
```

`apps/api/Procfile`:

```text
release: python -m alembic upgrade head
web: python -m uvicorn scene_api.main:create_app --factory --host 0.0.0.0 --port $PORT --no-access-log
```

The release phase must finish before the web dyno starts. If the migration fails, fix the database URL or migration and redeploy; never bypass the release command.

Optional seed and administrator steps, run once after the first successful release:

```bash
heroku run --app <heroku-api-app> -- uv run python -m scene_api.seed_events
heroku run --app <heroku-api-app> -- uv run python -m scene_api.cinema_import season
heroku run --app <heroku-api-app> -- uv run python -m scene_api.cinema_import generate
# Optional, only when OMDB_API_KEY is configured:
heroku run --app <heroku-api-app> -- uv run python -m scene_api.cinema_import omdb
heroku run --app <heroku-api-app> -- uv run python -m scene_api.provision_admin <admin-email> --name "Scene Admin"
```

The administrator command prompts for the password. Do not put the password in a command argument or commit it. Re-running the seeds is safe: `seed_events` inserts missing occurrences and `cinema_import generate` does not duplicate existing screenings.

## 3. Vercel frontend

1. Import the repository into Vercel. Keep the project root at the repository root; `vercel.json` supplies the workspace build command and `apps/web/dist` output.
2. Set **Production** environment variable `VITE_API_BASE_URL=https://<heroku-api-app>.herokuapp.com`. Set the same variable for Preview if previews should call the API.
3. Deploy with the dashboard or CLI:

   ```bash
   vercel --prod
   ```

4. `vercel.json` serves real files first and falls back to `index.html`, so direct navigation to `/movies/tt0816692`, `/bookings` and `/admin` works on refresh.
5. Copy the final Vercel production origin into Heroku `CORS_ORIGINS`. It must be an exact JSON array, for example `["https://scene-example.vercel.app"]`, with no trailing slash or wildcard.

The browser calls the Heroku URL directly. No Vercel serverless proxy is required, which keeps the API and database connections on Heroku.

## 4. Production environment variables

| Variable | Service | Required | Value |
| --- | --- | --- | --- |
| `APP_ENV` | Heroku | Yes | `production` |
| `DATABASE_URL` | Heroku | Yes | Supabase session-pooler URL using `postgresql+psycopg` and `sslmode=require`. |
| `JWT_SECRET` | Heroku | Yes | Random value of at least 32 bytes, for example `openssl rand -hex 32`. |
| `CORS_ORIGINS` | Heroku | Yes for the browser | JSON array containing the exact Vercel origin. |
| `DEMO_AUTH_ENABLED` | Heroku | No | `false` by default. Use only for an opted-in reviewer demo. |
| `OMDB_API_KEY` | Heroku | No | Server-side metadata enrichment. |
| `MESSAGE_CENTRAL_CUSTOMER_ID` | Heroku | No | VerifyNow customer ID for phone sign-in. |
| `MESSAGE_CENTRAL_AUTH_TOKEN` | Heroku | No | VerifyNow token; keep it server-side. |
| `VITE_API_BASE_URL` | Vercel | Yes | Public Heroku API origin. |

Do not expose `DATABASE_URL`, `JWT_SECRET`, OMDb or Message Central credentials to Vercel or the browser. Only `VITE_*` values are public by design.

## 5. Verify the deployment

Replace the placeholders with the deployed origins:

```bash
curl -fsS https://<heroku-api-app>.herokuapp.com/api/health
curl -fsS https://<heroku-api-app>.herokuapp.com/api/health/ready
curl -i -X OPTIONS https://<heroku-api-app>.herokuapp.com/api/events \
  -H 'Origin: https://<vercel-project>.vercel.app' \
  -H 'Access-Control-Request-Method: GET' \
  -H 'Access-Control-Request-Headers: authorization'
```

The readiness response must report a ready database. The preflight response must include `access-control-allow-origin: https://<vercel-project>.vercel.app`; a missing or different origin means `CORS_ORIGINS` is wrong. Then open the Vercel site, register a fresh customer, book a future event, confirm it in **My Bookings**, and cancel it. Check the Heroku logs for request IDs and errors.

If reviewer demo access is enabled, set `DEMO_AUTH_ENABLED=true`, restart/redeploy the API, open **Try demo**, and confirm that each entry creates a new isolated **Demo account**. Set it back to `false` and restart when review ends.

## Operational notes

- Run `python -m scene_api.demo_inventory` and `python -m scene_api.auth_limits` every minute as scheduled jobs if demo mode or shared authentication limits are used.
- Keep the Heroku dyno count consistent with `JWT_SECRET`; a stable secret is required when more than one process issues tokens.
- The API logs route templates and request IDs, not query strings or request bodies. Do not add credential logging.
- The browser stores its bearer token in tab-scoped `sessionStorage`. Enforce HTTPS on both hosts.
- The demo uses simulated screenings, seat maps, prices and reservations. No real payment, ticket sale or cinema availability is claimed.
