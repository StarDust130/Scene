# Phase 5E verification

Seat selection stays local until the booking transaction commits. Scene intentionally omits temporary seat holds and hold countdowns. Existing reviewer reservation expiry is a separate policy for already confirmed demo bookings. VerifyNow was manually verified by the project owner during Phase 2. The authentication flows and rate limits are unchanged.

Tickets use the authenticated booking response or owner-scoped booking history. Both cinema and general events show the stored total, showtime, status and reference. Cinema tickets also show the screen and allocated seat labels. QR codes encode the booking reference alone. There is no reference lookup endpoint. The share sheet receives the event name, status and demo disclaimer, without a reference or link. PDF generation runs locally and loads on demand. Artwork that cannot be read across origins uses local art in the PDF. Exported files record the status at export time.

The administrator dashboard queries PostgreSQL in one statement. The period applies to the booking creation timestamp. Activity and rankings use confirmed reservations in the selected period. Cancellation counts include reservations created in that period whose current status is cancelled. Upcoming capacity is independent of the period and excludes simulated blocks from the utilization denominator. Reviewer reservations appear separately. Reservation value uses stored decimal totals and excludes cancelled reservations. Recent activity includes no customer identifiers.

To verify manually, sign in, book a general event or screening, and open **View ticket** after confirmation or from **My Bookings**. Compare the displayed, downloaded and printed date, seats, total and status. Scan the QR and compare it to **Copy booking reference**. Cancel the booking and open the ticket again. As an administrator, open the overview and compare the date filters and activity to known reservations. An empty period should show zero totals and the empty activity message.

The first analytics regression returned HTTP 404 before its route existed. The first ticket test failed to resolve the new payload module. Both results were observed before implementation. No RED or GREEN commits were created.

## Results

- `npm run check` passed with 151 PostgreSQL tests, including the existing contention cases, and 10 frontend tests. It also ran the production build, lint, Ruff format and Pyright. Alembic reported no pending metadata operations.
- Standard Playwright passed 20 tests. The screenshot-enabled live PostgreSQL suite passed 10 journeys. Both affected live journeys passed again after the final PDF compression and metric font changes.
- The generated download and Chromium's print output each rendered as one page. Both QR codes decoded with zbar to the reference printed on the ticket. The sample showed seat A2, the historical ₹299.33 total, confirmed status and the admission disclaimer. The cancelled view displayed Cancelled and retained the original seat and total.
- Native share-sheet behavior and physical printer output were outside the Chromium run. Browsers without the Web Share API still offer direct reference copy and PDF download.

| Evidence | Mobile | Desktop |
| --- | --- | --- |
| Confirmed ticket | [390px](screenshots/phase-5e/digital-ticket-390.jpg) | [1440px](screenshots/phase-5e/digital-ticket-1440.jpg) |
| Cancelled ticket | [390px](screenshots/phase-5e/cancelled-ticket-390.jpg) | [1440px](screenshots/phase-5e/cancelled-ticket-1440.jpg) |
| Analytics | [390px](screenshots/phase-5e/analytics-390.jpg) | [1440px](screenshots/phase-5e/analytics-1440.jpg) |

[Downloaded PDF preview](screenshots/phase-5e/ticket-render.png) · [Print preview](screenshots/phase-5e/ticket-print-render.png)
