# Scene — Agent instructions

This is a fresh Incubyte Event Ticket Booking System assessment. The original PDF is the source of truth. Read `docs/requirements.md` and `docs/architecture.md` first.

## Mandatory workflow
- Implement one small observable behaviour at a time. Write its test first; run it and verify failure for the intended reason. Stop and show the result before implementation unless the user explicitly authorizes autonomous cycles.
- Commit the failing test (RED), implement the minimum correct change, rerun relevant tests (GREEN), then refactor only when useful and rerun tests. Commit each meaningful stage. Never fabricate a TDD history or weaken tests to pass.
- Every AI-assisted commit must include the actual tool's `Co-authored-by: Tool Name <AI@users.noreply.github.com>` trailer. Include all assisting tools where applicable. Do not commit without user authorization.
- Preserve all original assessment-related AI sessions in `prompts/` or complete public share links. Redact only permitted credentials, personal information and local paths. No summaries or rewritten transcripts. Never copy unrelated sessions or secret files.
- The scaffold smoke checks are infrastructure checks; do not represent them as evidence of test-first business features.

## Engineering
- Prefer a modular monolith, typed interfaces, clear names and simple code. Do not add speculative layers or services.
- Preserve every specified REST route, field and business rule. Movie/showtime features must extend the event system, not replace the quantity booking API.
- Enforce authorization, uniqueness and inventory consistency on the server and database. Use PostgreSQL transactions for booking and cancellation; exercise contention with PostgreSQL integration tests, not SQLite mocks.
- Strictly validate integer quantities, event start times and prices. Store money as exact decimal values or integer minor units; preserve booking-time total. Use timezone-aware timestamps.
- Never introduce secrets into code, browser bundles, logs, screenshots or prompts. Do not allow public registration to assign admin privileges.
- Keep email/password login and JWT flows usable without external services. Phone OTP is an optional verified integration, not a substitute for required routes.
- Run targeted tests during development and full quality checks before final submission.

## Product
- Premium District-inspired responsive experience with original branding. Use real movie metadata and licensed/attributed venue data. Label simulated showtimes, prices, layouts and inventory clearly. No real payments, ticket sales or claims of live cinema availability.
- Seed deterministic local demo data and keep core functionality usable without third-party API credentials.
- Prioritize required assessment behaviour over optional features; do not implement unrelated functionality.
