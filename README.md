# Scene

Your city. Your people. Your scene.

A demo entertainment booking application for the Incubyte software craftsmanship assessment. Actual movie/venue metadata is planned; demo screening schedules, seating, pricing and ticket reservations will not represent live cinema inventory or real sales.

**Status:** initial infrastructure scaffold only. No booking or authentication features are implemented yet.

## Prerequisites
- Node.js 24 LTS (or 22.12+), npm, Git, uv, Docker with Compose.

## First-time setup
```bash
bash setup.sh
npm run check
```
This initializes a new Git repository if none exists, installs frontend packages, syncs Python dependencies and creates local env files. Review and commit the generated `package-lock.json` and `apps/api/uv.lock`. It does not create commits.

```bash
docker compose up -d db
npm run dev
```
Frontend: http://localhost:5173 · API docs: http://localhost:8000/docs

Local database is exposed only on loopback port 5433. Local-only credentials are documented in the env example. `scene_test` is created at first database initialization. Never use these credentials in deployment. The API does not yet load environment settings or connect to the database; add that in the next TDD cycle.

## Quality checks
```bash
npm run check
npm run test:api
npm run test:web
npm run build
```
Optional browser smoke test:
```bash
cd apps/web
npx playwright install chromium
npm run test:e2e
```
After setup, GitHub Actions checks both applications. Do not claim test results until the commands actually run. CI runs unit/smoke checks and provides PostgreSQL for future integration tests; Playwright can be added to CI after the booking flow exists.

Optional Shadcn UI initialization (run from `apps/web`): `npx shadcn@latest init`. Tailwind and the `@/` alias are preconfigured. Review generated changes before committing.

## Documentation
- [Assessment checklist](docs/requirements.md)
- [Architecture and development order](docs/architecture.md)
- [AI and TDD working rules](AGENTS.md)

## Screenshots and test report
Add actual screenshots and a final test report after implementing the project. No fabricated results.

## My AI Usage
ChatGPT generated this initial scaffold and assisted with planning. Complete this section after development to describe all AI tools actually used, how much code they generated, how the implementation was reviewed and tested, and what was learned. Store complete original assessment-related AI history in `prompts/` or provide full share links. Do not claim manual implementation or review that did not occur.
