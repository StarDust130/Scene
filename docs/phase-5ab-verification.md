# Scene · Phase 5A and 5B

## Product and design

The signed-in experience uses cinematic ink, warm cream, lime actions and coral or lilac illustrations. The admin workspace uses light form surfaces and a dark navigation rail. Space Grotesk headings and Plus Jakarta Sans controls use local Latin variable WOFF2 builds from Fontsource under the SIL Open Font License. The supplied logo, favicon and WebP collection are the only bundled image sources. SVG orbits frame category illustrations. Event artwork prefers the supplied banner or poster URL with a local fallback. No external movie metadata or invented film posters were added.

The first available future event on the unfiltered home page drives the spotlight. Category links use the six API categories. The movie view uses portrait artwork. Search is submit-based. The location control opens a searchable manual chooser, and keeping All cities exposes free-text city filtering. No location permission is requested. The account screen uses the profile returned by the API, which omits the verified phone number.

The event page combines details and quantity checkout. The receipt includes persisted status, reference, venue, start, quantity, total and any demo expiry. The ticket collection labels upcoming, past, archived and cancelled records in the paginated history. The history response omits poster and category data, so stubs use ticket illustrations and eligible event links open the full artwork. Administration has an overview with management shortcuts, a searchable event list and an inventory view. The overview makes no aggregate claims.

## Observed test-first work

| Check | First result | After implementation |
| --- | --- | --- |
| Password guidance and malformed SMS acknowledgement | Two failed, five passed | Seven passed |
| City choice, persistence, movie filtering and account | Choose city missing | Passed |
| Featured event, range validation and return URL | View event missing | Passed |
| Quantity and receipt, malformed booking response | Add ticket and Retry booking missing | Both passed |
| Admin navigation and cancellation | Manage events link and cancellation dialog missing | Both passed |
| Keyboard city dialog | Escape left the trigger inactive in the first live run | Closing during layout cleanup restored focus |
| Mobile checkout with long content | Missing shortcut, then ambiguous ticket label | Passed at 320px |
| Incomplete profile and history detail navigation | No restoration error or ticket link | Both passed |

Local commits before the owner stopped commits were `0498cb3` (design foundations), `170ac2b` (auth tests), `761d1b9` (onboarding) and `d5c3b56` (city test). All subsequent changes remain in the working tree. The last commit alone lacks the city implementation. No push or remote CI run was performed.

## Local quality gates

| Command from repository root | Result |
| --- | --- |
| `npm run check` | Passed. Production build, TypeScript, ESLint, 8 Vitest tests, Ruff lint and formatting, Pyright and 122 API tests including real PostgreSQL transactions |
| `(cd apps/api && uv run pytest -q tests/test_bookings.py tests/test_registration.py -k 'concurrency or concurrent_shared')` | 17 passed, 44 deselected |
| `SCENE_REVIEW=/tmp/scene-review npm run test:e2e -w @scene/web` | 20 passed in Chromium |
| `SCENE_BOOKING_E2E=1 SCENE_REVIEW=/tmp/scene-review npm run test:e2e -w @scene/web` | 6 passed in Chromium against a migrated, seeded PostgreSQL test schema |

The existing Fast Refresh export warning and Starlette TestClient deprecation remain. jsdom reported its missing scrollTo implementation. Browser navigation was exercised in Chromium. SCENE_REVIEW enables screenshot capture and extra layout checks. The existing CI commands select the same suites without capture. A separate live rerun without capture was declined. Remote CI is unverified.

The live tests cover existing-customer login with combined name, category, venue, city, dates and price filters at 390 and 1440 pixels, saved prices after an admin edit, account isolation, cancellation and restored seats. Native OTP uses a provider double and checks both the customer route denial and API 403. Registration logs the new user in, then a simulated lost response after HTTP 201 exercises reload and replay. The same key returned one persisted booking. Cancellation restored availability. That deliberately aborted POST produced the expected network error. Demo history contained a future expiry. Admin creation, IST round-trip, edit, add-seats and archive were checked with follow-up API reads. No real SMS was sent.

## Visual and accessibility review

Chromium captures and scroll-width checks covered phone entry, home, event checkout and admin events at 320, 360, 390, 430, 768, 1024, 1280, 1440 and 1920 CSS pixels. Other live screens used 390, 768 and 1440. Loading and disconnected states used controlled browser responses. The review caught a wrapping wordmark at 320px, repeated hero artwork, unused space in single-movie results and a sticky confirmation action covering quantity controls. The revised layout keeps the wordmark together, separates hero and card art, pairs the portrait with details and uses a mobile link to the quantity panel. Desktop checkout stays beside event information.

Keyboard checks included OTP typing and backspace, Enter submission, city dialog Escape and focus restoration, retry, cancellation and admin editing. Native dialogs contain focus. Visible focus rings, labelled controls, textual status, live feedback, safe-area padding and reduced-motion rules are included. This was a Chromium review, with no external accessibility certification, screen reader audit, physical handset or live SMS test.

### Selected screenshots

- [Phone](screenshots/phase-5ab/phone-1440.jpg), [320px](screenshots/phase-5ab/phone-320.jpg), [email](screenshots/phase-5ab/email-390.jpg), [registration](screenshots/phase-5ab/register-390.jpg), [OTP](screenshots/phase-5ab/otp-390.jpg), [demo](screenshots/phase-5ab/demo-390.jpg)
- [Desktop](screenshots/phase-5ab/home-1440.jpg), [tablet](screenshots/phase-5ab/home-768.jpg), [mobile](screenshots/phase-5ab/home-390.jpg), [location](screenshots/phase-5ab/city-390.jpg), [filters](screenshots/phase-5ab/filters-768.jpg), [movies](screenshots/phase-5ab/movies-1440.jpg), [events](screenshots/phase-5ab/events-1440.jpg)
- [Details](screenshots/phase-5ab/checkout-1440.jpg), [quantity](screenshots/phase-5ab/quantity-390.jpg), [receipt](screenshots/phase-5ab/confirmation-390.jpg), [empty history](screenshots/phase-5ab/empty-768.jpg), [ticket](screenshots/phase-5ab/history-390.jpg), [cancellation](screenshots/phase-5ab/cancel-390.jpg), [account](screenshots/phase-5ab/account-768.jpg)
- [Overview](screenshots/phase-5ab/overview-1440.jpg), [events](screenshots/phase-5ab/admin-1440.jpg), [mobile admin](screenshots/phase-5ab/admin-320.jpg), [create](screenshots/phase-5ab/create-1440.jpg), [edit](screenshots/phase-5ab/edit-768.jpg), [inventory](screenshots/phase-5ab/inventory-390.jpg), [loading](screenshots/phase-5ab/loading.jpg), [offline](screenshots/phase-5ab/offline.jpg)

## Manual verification

1. Follow the [first-time setup](../README.md#first-time-setup). Register with an email and a password of at least 12 characters. Sign out, sign back in and reload.
2. Choose a city, reload, switch to All cities and submit a name. Try reversed ranges in Filters, then valid filters. Open the result and return to the search.
3. Note availability. Reserve two tickets, compare the total with the receipt, open My Bookings and cancel. Reopen the event to check restoration. Visit /admin as a customer and verify denial.
4. Provision an admin using the README command. Create a uniquely coded future event, edit its price, use Inventory to add seats, reload and archive the event from Manage events.
5. Optionally enable the reviewer flag as documented. Use Try demo and verify expiration in history. For offline OTP testing use the live suite. Real provider credentials can incur SMS charges.

All reservations are simulations. External film and venue integrations, seat assignment, QR tickets and payments are outside this phase. The original AI session exports and final submission report remain pending for Phase 6.
