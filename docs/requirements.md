# Assessment requirements

Source: [Incubyte Event Ticket Booking System assessment](https://drive.google.com/file/d/1x8nSpj2sd33phGl0xCqrxhf4jz1_SXQr/view). This is a working checklist, not a substitute for the PDF.

## Required API

| Method | Path | Access |
|---|---|---|
| POST | /api/auth/register | Public |
| POST | /api/auth/login | Public |
| POST | /api/events | Admin |
| GET | /api/events | Authenticated |
| GET | /api/events/search | Authenticated |
| PUT | /api/events/:id | Admin |
| DELETE | /api/events/:id | Admin |
| POST | /api/events/:id/book | Authenticated |
| POST | /api/events/:id/add-seats | Admin |
| GET | /api/bookings/me | Authenticated |
| POST | /api/bookings/:id/cancel | Booking owner |

- [ ] Persistent database, JWT registration and login
- [ ] Events: unique ID/code, name, venue, category, datetime, ticket price, available seats
- [ ] Upcoming events and search by name, venue, category, date range, price range
- [ ] Reject duplicate codes on create/update
- [ ] Book strictly positive integer quantities, no overbooking or past events; rejected requests leave inventory unchanged
- [ ] Persist booking user, event, ticket count, booking-time total price, booking datetime and confirmed/cancelled status
- [ ] Only owner can cancel before event starts; restore inventory exactly once
- [ ] React + Tailwind forms, event list, filters, quantity booking, disabled unavailable booking, My Bookings, cancellation, admin forms and add-seats UI
- [ ] Clear errors, meaningful tests, real red-green-refactor commits, clean code

## Optional extras (after required features)
- [ ] OMDb movie metadata, posters, ratings and descriptions with attribution and deterministic fixtures
- [ ] City-based cinema browsing with attributed venue data
- [ ] Clearly labelled simulated showtimes and seat maps; consistent shared inventory with quantity API
- [ ] QR demo ticket, OTP, accessible responsive UI, deployment

## Submission
- [ ] New repository with first commit after receiving assessment
- [ ] Public repository or verified Git bundle
- [ ] README: overview, backend/frontend setup, screenshots, detailed My AI Usage
- [ ] Actual test report and all original AI conversations (or full share links)
- [ ] Co-author trailers on all AI-assisted commits
- [ ] Optional live demo

Deadline: 13 December 2026, 10 PM IST. Submit via https://forms.gle/DJWQJkLJSkimkq5RA.
