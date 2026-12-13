# Scene — Agent instructions

This is a fresh Incubyte Event Ticket Booking System assessment. The original PDF is the source of truth. Read `docs/requirements.md` and `docs/architecture.md` first.

## Mandatory workflow
- Make small, atomic, feature-specific commits throughout development. Keep each commit focused on one observable behaviour or supporting change. Commit each stage as it happens and never batch an entire phase into one commit.
- For new feature work, follow genuine Red-Green-Refactor for every meaningful feature during implementation. Use descriptive Conventional Commits.
  1. RED — Write and run the tests, verify the expected failure, and commit before implementation. Example commit: `test(auth): define user registration behaviour`. Show the RED result and pause unless the user authorizes autonomous cycles.
  2. GREEN — Implement the behaviour, run the tests, verify they pass, and commit. Example commit: `feat(auth): implement user registration`.
  3. REFACTOR — Improve the implementation where needed, rerun the tests, verify they pass, and commit the refactor. Example commit: `refactor(auth): simplify registration service`.
- Repeat the cycle for the next behaviour, such as `test(auth): define invalid credentials behaviour` followed by `feat(auth): implement credential validation`.
- For the Phase 0–4 hardening task, the owner authorized autonomous local RED and GREEN commits without intermediate approval. Record each observed result. Earlier commits preserve the history as it occurred.
- Never fabricate Git history or test results. Never weaken tests to make them pass.
- Include accurate `Co-authored-by` trailers for every AI tool that contributed to a commit. Every Codex-assisted commit must contain exactly `Co-authored-by: Codex <noreply@openai.com>` as its Codex trailer. For OpenCode with DeepSeek, use `Co-authored-by: OpenCode with DeepSeek <deepseek@ai.invalid>`. Never use the generic `AI@users.noreply.github.com` address in a co-author trailer. Do not commit without user authorization.
- Preserve all original assessment-related AI sessions in `prompts/` or complete public share links. Redact only permitted credentials, personal information and local paths. No summaries or rewritten transcripts. Never copy unrelated sessions or secret files.
- Update `ROADMAP.md` after verifying completed functionality.
- The scaffold smoke checks are infrastructure checks; do not represent them as evidence of test-first business features.

## Engineering
- Prefer a modular monolith, typed interfaces, clear names and simple code. Do not add speculative layers or services.
- Preserve every specified REST route, field and business rule. Movie/showtime features must extend the event system, not replace the quantity booking API.
- Enforce authorization, uniqueness and inventory consistency on the server and database. Use PostgreSQL transactions for booking and cancellation; exercise contention with PostgreSQL integration tests, not SQLite mocks.
- Strictly validate integer quantities, event start times and prices. Store money as exact decimal values or integer minor units; preserve booking-time total. Use timezone-aware timestamps.
- Never introduce secrets into code, browser bundles, logs, screenshots or prompts. Do not allow public registration to assign admin privileges.
- Keep email/password login and JWT flows usable without external services. Phone OTP is an optional verified integration, not a substitute for required routes.
- Keep reviewer demo authentication opt-in and disabled by default. Demo logins must create isolated customer identities, never use the SMS provider or look up real credentials, and receive access only to their own private data.
- Run targeted tests during development and full quality checks before final submission.

## Product
- Premium District-inspired responsive experience with original branding. Use real movie metadata and licensed/attributed venue data. Label simulated showtimes, prices, layouts and inventory clearly. No real payments, ticket sales or claims of live cinema availability.
- Seed deterministic local demo data and keep core functionality usable without third-party API credentials.
- Prioritize required assessment behaviour over optional features; do not implement unrelated functionality.
