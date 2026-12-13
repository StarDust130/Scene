import { expect, test } from './mocks';

const event = {
  id: 'evt',
  code: 'JAZZ',
  poster_url: null,
  banner_url: null,
  name: 'Coastal Jazz',
  venue: 'Harbour Hall',
  city: 'Mumbai',
  description: 'A simulated evening.',
  category: 'concert',
  starts_at: '2032-01-01T12:00:00Z',
  ticket_price: '125.50',
  capacity: 4,
  available_seats: 4,
  is_simulated: true,
};
const booking = {
  id: 'booking-reference',
  event_id: event.id,
  tickets: 3,
  unit_price: '125.50',
  total_price: '376.50',
  status: 'confirmed',
  can_cancel: true,
  booked_at: '2026-12-13T11:30:00Z',
  cancelled_at: null,
  expires_at: null,
  cancellation_reason: null,
  event: { ...event, archived_at: null },
};

test.beforeEach(async ({ page }) => {
  const claims = Buffer.from(JSON.stringify({ exp: Math.floor(Date.now() / 1000) + 90 })).toString(
    'base64url',
  );
  await page.addInitScript(
    (token) => sessionStorage.setItem('scene.session', token),
    `test.${claims}.test`,
  );
  await page.route('**/api/auth/me', (route) =>
    route.fulfill({ json: { id: 'guest', email: null, name: 'Guest', role: 'customer' } }),
  );
});

test('quantity, price, submission protection and refreshed inventory', async ({ page }) => {
  let remaining = 4;
  let posted = 0;
  await page.route('**/api/events/evt', (route) =>
    route.fulfill({ json: { ...event, available_seats: remaining } }),
  );
  await page.route('**/api/events/evt/book', async (route) => {
    posted++;
    expect(route.request().postDataJSON()).toEqual({ tickets: 3 });
    await new Promise((resolve) => setTimeout(resolve, 300));
    remaining -= 3;
    return route.fulfill({ status: 201, json: booking });
  });
  await page.goto('/events/evt');
  const quantity = page.getByLabel('Tickets');
  await quantity.fill('5');
  await expect(page.getByRole('button', { name: 'Confirm demo booking' })).toBeDisabled();
  await quantity.fill('3');
  await expect(page.getByText('Estimated total ₹376.50')).toBeVisible();
  await page.getByRole('button', { name: 'Confirm demo booking' }).click();
  await expect(page.getByRole('button', { name: 'Booking…' })).toBeDisabled();
  await expect(page.getByText('Booking confirmed')).toBeVisible();
  await expect(page.getByText(booking.id)).toBeVisible();
  await expect(page.getByText('1 seats available')).toBeVisible();
  expect(posted).toBe(1);
});

test('inventory conflicts refresh availability and disable sold-out bookings', async ({ page }) => {
  let remaining = 4;
  await page.route('**/api/events/evt', (route) =>
    route.fulfill({ json: { ...event, available_seats: remaining } }),
  );
  await page.route('**/api/events/evt/book', (route) => {
    remaining = 0;
    return route.fulfill({
      status: 409,
      json: { error: { message: 'There are not enough seats available.' } },
    });
  });
  await page.goto('/events/evt');
  await page.getByRole('button', { name: 'Confirm demo booking' }).click();
  await expect(page.getByRole('alert')).toHaveText('There are not enough seats available.');
  await expect(page.getByText('Sold out')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Confirm demo booking' })).toBeDisabled();
});

test('past events cannot be booked', async ({ page }) => {
  await page.route('**/api/events/evt', (route) =>
    route.fulfill({ json: { ...event, starts_at: '2020-01-01T12:00:00Z' } }),
  );
  await page.goto('/events/evt');
  await expect(page.getByText('This event has already started.')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Confirm demo booking' })).toBeDisabled();
});

test('history handles loading, error, empty and cancellation conflicts', async ({ page }) => {
  let status: 'error' | 'empty' | 'confirmed' | 'cancelled' = 'error';
  await page.route('**/api/bookings/me?*', async (route) => {
    if (status === 'error') {
      await new Promise((resolve) => setTimeout(resolve, 300));
      return route.fulfill({ status: 503, json: { error: { message: 'History unavailable.' } } });
    }
    const items =
      status === 'empty'
        ? []
        : [
            {
              ...booking,
              status,
              can_cancel: status === 'confirmed',
            },
          ];
    return route.fulfill({ json: { items, total: items.length } });
  });
  await page.route('**/api/bookings/booking-reference/cancel', (route) => {
    status = 'cancelled';
    return route.fulfill({
      status: 409,
      json: { error: { message: 'This booking is already cancelled.' } },
    });
  });
  await page.goto('/bookings');
  await expect(page.getByRole('status')).toHaveText('Loading bookings…');
  await expect(page.getByRole('alert')).toContainText('History unavailable.');
  status = 'empty';
  await page.getByRole('button', { name: 'Retry' }).click();
  await expect(page.getByText('You have no bookings yet.')).toBeVisible();
  status = 'confirmed';
  await page.reload();
  await expect(page.getByText('₹125.50 per ticket')).toBeVisible();
  await page.getByRole('button', { name: 'Cancel booking' }).click();
  await expect(page.getByRole('dialog', { name: 'Cancel this booking?' })).toBeVisible();
  await expect(page.getByText('Cancel this booking?')).toBeVisible();
  await page.getByRole('button', { name: 'Confirm cancellation' }).click();
  await expect(page.getByRole('alert')).toHaveText('This booking is already cancelled.');
  await expect(page.getByText('Cancelled', { exact: true })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Cancel booking' })).toHaveCount(0);
});

test('catalogue cards offer booking and disable it for sold-out events', async ({ page }) => {
  await page.route('**/api/events/search?*', (route) =>
    route.fulfill({
      json: {
        items: [event, { ...event, id: 'sold-out', name: 'Sold-out show', available_seats: 0 }],
        total: 2,
      },
    }),
  );
  await page.route('**/api/events/evt', (route) => route.fulfill({ json: event }));
  await page.goto('/');
  const unavailable = page.getByRole('listitem').filter({ hasText: 'Sold-out show' });
  await expect(unavailable.getByRole('button', { name: 'Book', exact: true })).toBeDisabled();
  const available = page.getByRole('listitem').filter({ hasText: event.name });
  await available.getByRole('link', { name: 'Book', exact: true }).click();
  await expect(page.getByLabel('Tickets')).toBeVisible();
});

test('an ambiguous booking request keeps the same key after reload', async ({ page }) => {
  const keys: Array<string | undefined> = [];
  await page.route('**/api/events/evt', (route) => route.fulfill({ json: event }));
  await page.route('**/api/events/evt/book', (route) => {
    keys.push(route.request().headers()['idempotency-key']);
    return keys.length === 1 ? route.abort() : route.fulfill({ status: 201, json: booking });
  });
  await page.goto('/events/evt');
  await page.getByLabel('Tickets').fill('3');
  await page.getByRole('button', { name: 'Confirm demo booking' }).click();
  await expect(page.getByRole('alert')).toBeVisible();
  await page.reload();
  await page.getByRole('button', { name: 'Retry booking' }).click();
  await expect(page.getByText('Booking confirmed')).toBeVisible();
  expect(keys[0]).toMatch(/^[0-9a-f-]{36}$/);
  expect(keys[1]).toBe(keys[0]);
});

test('a replay of a cancelled reservation displays its actual status', async ({ page }) => {
  await page.route('**/api/events/evt', (route) => route.fulfill({ json: event }));
  await page.route('**/api/events/evt/book', (route) =>
    route.fulfill({
      status: 201,
      json: { ...booking, status: 'cancelled', can_cancel: false },
    }),
  );
  await page.goto('/events/evt');
  await page.getByRole('button', { name: 'Confirm demo booking' }).click();
  await expect(page.getByRole('heading', { name: 'Booking already cancelled' })).toBeVisible();
});

test('quantity stepper and confirmation show the persisted place and time', async ({ page }) => {
  await page.route('**/api/events/evt', (route) => route.fulfill({ json: event }));
  await page.route('**/api/events/evt/book', (route) => route.fulfill({ status: 201, json: booking }));
  await page.goto('/events/evt');
  const plus = page.getByRole('button', { name: 'Add ticket' });
  await plus.click({ timeout: 5000 });
  await plus.click();
  await expect(page.getByText('Estimated total ₹376.50')).toBeVisible();
  await page.getByText('Confirm demo booking').click();
  await expect(page.getByRole('status').filter({ hasText: 'Booking confirmed' })).toContainText(
    'Harbour Hall, Mumbai',
  );
  await expect(page.getByRole('status').filter({ hasText: 'Booking confirmed' })).toContainText('2032');
});

test('invalid successful response preserves pending booking for explicit retry', async ({ page }) => {
  await page.route('**/api/events/evt', (route) => route.fulfill({ json: event }));
  await page.route('**/api/events/evt/book', (route) => route.fulfill({ status: 201, json: {} }));
  await page.goto('/events/evt');
  await page.getByText('Confirm demo booking').click();
  await expect(page.getByRole('button', { name: 'Retry booking' })).toBeVisible({ timeout: 5000 });
});

test('upcoming ticket links to event artwork and returns to history', async ({ page }) => {
  await page.route('**/api/bookings/me?*', (route) =>
    route.fulfill({ json: { items: [booking], limit: 12, total: 1, offset: 0 } }),
  );
  await page.route('**/api/events/evt', (route) => route.fulfill({ json: event }));
  await page.goto('/bookings');
  await page.getByRole('link', { name: 'Coastal Jazz' }).click({ timeout: 5000 });
  await expect(page.getByText(event.description)).toBeVisible();
  await page.getByText('Back to bookings').click();
  await expect(page.getByText('Total ₹376.50')).toBeVisible();
});
