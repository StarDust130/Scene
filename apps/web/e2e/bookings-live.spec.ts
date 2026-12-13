import { randomUUID } from 'node:crypto';
import { expect, test, type Page } from '@playwright/test';

const api = 'http://127.0.0.1:8194/api';
const password = 'booking-browser-fixture';

for (const width of [390, 1440]) {
  test(`live booking, history and restored availability at ${width}px`, async ({ page, request }) => {
    await page.setViewportSize({ width, height: 900 });
    const adminLogin = await request.post(api + '/auth/login', {
      data: { email: 'booking-admin@example.com', password },
    });
    expect(adminLogin.status()).toBe(200);
    const admin = { Authorization: 'Bearer ' + (await adminLogin.json()).access_token };
    const fixture = 'Show-' + randomUUID().slice(0, 8);
    const created = await request.post(api + '/events', {
      headers: admin,
      data: {
        code: fixture,
        name: fixture,
        venue: 'Test Hall',
        city: 'Pune',
        description: 'Browser integration fixture.',
        category: 'concert',
        ticket_price: '125.50',
        starts_at: new Date(Date.now() + 3 * 86400000).toISOString(),
        capacity: 10,
      },
    });
    expect(created.status()).toBe(201);
    const event = await created.json();
    const email = randomUUID() + '@example.com';
    const registered = await request.post(api + '/auth/register', {
      data: { email, password, name: 'Browser customer' },
    });
    expect(registered.status()).toBe(201);

    await page.goto('/');
    await page.getByText('Use email instead').click();
    await page.getByLabel('Email', { exact: true }).fill(email);
    await page.getByLabel('Password', { exact: true }).fill(password);
    await page.getByRole('button', { name: 'Sign in', exact: true }).click();
    await page.getByLabel('Search events').fill(fixture);
    await page.getByRole('button', { name: 'Filters', exact: true }).click();
    await page.getByLabel('Category').selectOption('concert');
    for (const [field, value] of Object.entries({
      City: 'Pune',
      Venue: 'Test Hall',
      'From date (IST)': new Date().toISOString().slice(0, 10),
      'To date (IST)': new Date(Date.now() + 7 * 86400000).toISOString().slice(0, 10),
      'Minimum price': '100',
      'Maximum price': '150',
    }))
      await page.getByLabel(field, { exact: true }).fill(value);
    await page.getByText('Apply filters').click();
    await page.getByRole('link', { name: fixture, exact: true }).click();
    await page.getByLabel('Tickets').fill('3');
    await expect(page.getByText('Estimated total ₹376.50')).toBeVisible();
    await page.getByRole('button', { name: 'Confirm demo booking' }).click();
    await expect(page.getByText('Booking confirmed')).toBeVisible();
    await expect(page.getByText('7 seats available')).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);

    const updated = await request.put(api + '/events/' + event.id, {
      headers: admin,
      data: { ticket_price: '220.00' },
    });
    expect(updated.status()).toBe(200);
    await page.getByRole('status').getByRole('link', { name: 'My Bookings' }).click();
    await expect(page.getByText('₹125.50 per ticket')).toBeVisible();
    await expect(page.getByText('Total ₹376.50')).toBeVisible();
    const otherHistory = await request.get(api + '/bookings/me', { headers: admin });
    expect((await otherHistory.json()).items).toEqual([]);
    await page.getByRole('button', { name: 'Cancel booking' }).click();
    await page.getByRole('button', { name: 'Confirm cancellation' }).click();
    await expect(page.getByText('Booking cancelled.', { exact: true })).toBeVisible();
    await expect(page.getByText('Cancelled', { exact: true })).toBeVisible();
    await expect(page.getByText('Total ₹376.50')).toBeVisible();
    await page.goto('/events/' + event.id);
    await expect(page.getByText('10 seats available')).toBeVisible();
    expect((await request.delete(api + '/events/' + event.id, { headers: admin })).status()).toBe(204);
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
  });
}

const widths = [320, 360, 390, 430, 768, 1024, 1280, 1440, 1920];
async function review(page: Page, name: string, views = [390, 768, 1440]) {
  if (!process.env.SCENE_REVIEW) return;
  const original = page.viewportSize()!;
  for (const width of views) {
    await page.setViewportSize({ width, height: 900 });
    await page.evaluate(async () => {
      await document.fonts.ready;
      await Promise.all(
        Array.from(document.images)
          .filter((img) => img.loading !== 'lazy' || img.getBoundingClientRect().top < innerHeight)
          .map((img) => img.decode().catch(() => null)),
      );
      await Promise.all(
        document
          .getAnimations()
          .filter((a) => a.effect?.getTiming().iterations === 1)
          .map((a) => a.finished.catch(() => null)),
      );
    });
    const overflow = await page.evaluate(() =>
      [document.documentElement, ...document.querySelectorAll('dialog')]
        .filter((el) => el.scrollWidth > el.clientWidth + 1)
        .map((el) => el.tagName),
    );
    expect.soft(overflow, name + ' ' + width).toEqual([]);
    await page.screenshot({
      path: process.env.SCENE_REVIEW + '/' + name + '-' + width + '.jpg',
      quality: 85,
      fullPage:
        !['schedule', 'films-admin', 'venues-admin', 'season'].includes(name) &&
        width > 1120 &&
        !(await page.locator('dialog').count()),
      animations: 'disabled',
    });
  }
  await page.setViewportSize(original);
}
function observe(page: Page) {
  page.on('pageerror', (error) => {
    throw error;
  });
  page.on('console', (msg) => {
    if (msg.type() === 'error') console.log('Console error', msg.text().slice(0, 150));
  });
  page.on('requestfailed', (request) => {
    if (request.failure()?.errorText !== 'net::ERR_ABORTED')
      console.log('Request failed', new URL(request.url()).pathname);
  });
}
async function history(page: Page) {
  const response = await page.waitForResponse(
    (r) => r.url().includes('/bookings/me') && r.request().method() === 'GET',
  );
  return response.json();
}
test('native verification with offline provider and forbidden customer access', async ({
  page,
  request,
}) => {
  observe(page);
  await page.goto('/');
  await expect(page.getByLabel('Phone number')).toBeVisible();
  await review(page, 'phone', widths);
  await page.getByLabel('Phone number').fill('9876543210');
  await page.getByText('Send SMS code').click();
  const code = page.getByLabel('Verification code');
  await expect(code).toBeFocused();
  await review(page, 'otp');
  await code.pressSequentially('123455');
  await code.press('Backspace');
  await code.press('6');
  await code.press('Enter');
  await expect(page.getByText('Verified phone account')).toBeVisible();
  const token = await page.evaluate(() => sessionStorage.getItem('scene.session'));
  const response = await request.post(api + '/events', {
    headers: { Authorization: 'Bearer ' + token },
    data: {},
  });
  expect(response.status()).toBe(403);
  await page.goto('/admin');
  await expect(page.getByRole('alert')).toHaveText('Administrator access is required.');
});

test('register with email, recover a committed reservation after reload and cancel it', async ({
  page,
}) => {
  observe(page);
  await page.goto('/');
  await page.getByText('Use email instead').click();
  await review(page, 'email');
  await page.getByText('Create an account').click();
  await review(page, 'register');
  await page.getByLabel('Name', { exact: true }).fill('Scene Reviewer');
  await page.getByLabel('Email', { exact: true }).fill('viewer@example.com');
  await page.getByLabel('Password', { exact: true }).fill(password);
  await page.getByRole('button', { name: 'Create account' }).click();
  await expect(page.getByText('View event')).toBeVisible();
  await review(page, 'home', widths);
  await page.getByRole('button', { name: 'Choose city' }).press('Enter');
  await expect(page.getByRole('button', { name: 'Bengaluru' })).toBeVisible();
  await review(page, 'city');
  await page.keyboard.press('Escape');
  await expect(page.getByRole('button', { name: 'Choose city' })).toBeFocused();
  await page.getByRole('link', { name: 'Search', exact: true }).click();
  await page.getByText('Filters', { exact: true }).click();
  await review(page, 'filters');
  await page.keyboard.press('Escape');
  for (const [link, name] of [
    ['Movies', 'movies'],
    ['Events', 'events'],
    ['Account', 'account'],
    ['My Bookings', 'empty'],
  ]) {
    await page.getByRole('navigation', { name: 'Main' }).getByText(link, { exact: true }).click();
    await page.waitForLoadState('networkidle');
    await review(page, name);
  }
  await page.getByText('Discover events').click();
  await page.getByText('View event').click();
  await expect(page.getByLabel('Tickets')).toBeVisible();
  const before = await page.locator('.available').innerText();
  await review(page, 'checkout', widths);
  if (process.env.SCENE_REVIEW) {
    await page.setViewportSize({ width: 390, height: 850 });
    await page.getByRole('link', { name: 'Select tickets' }).click();
    await review(page, 'quantity', [390]);
    await page.setViewportSize({ width: 1280, height: 900 });
  }
  const keys: string[] = [];
  await page.route('**/api/events/*/book', async (route) => {
    keys.push(route.request().headers()['idempotency-key']);
    if (keys.length > 1) return route.continue();
    const result = await route.fetch();
    expect(result.status()).toBe(201);
    await route.abort();
  });
  await page.getByText('Confirm demo booking').click();
  await expect(page.getByRole('alert')).toBeVisible();
  await page.reload();
  await page.getByText('Retry booking').click();
  await expect(page.getByText('Booking confirmed')).toBeVisible();
  expect(keys).toHaveLength(2);
  expect(keys[0]).toBeTruthy();
  expect(keys[0]).toBe(keys[1]);
  await review(page, 'confirmation');
  const saved = history(page);
  await page.getByRole('status').getByText('My Bookings').click();
  expect((await saved).total).toBe(1);
  await expect(page.getByText('Cancel booking')).toBeVisible();
  await review(page, 'history');
  await page.getByText('Cancel booking').press('Enter');
  await review(page, 'cancel');
  const refreshed = history(page);
  await page.getByText('Confirm cancellation').click();
  const record = (await refreshed).items[0];
  expect(record.status).toBe('cancelled');
  await page.goto('/events/' + record.event_id);
  await expect(page.locator('.available')).toHaveText(before);
});

test('demo reservations carry a server expiry', async ({ page }) => {
  await page.goto('/');
  await page.getByText('Try demo').click();
  await review(page, 'demo');
  await page.getByText('Enter demo').click();
  await page.getByText('View event').click();
  await page.getByText('Confirm demo booking').click();
  await expect(page.getByText(/Expires /)).toBeVisible();
  const saved = history(page);
  await page.getByRole('status').getByText('My Bookings').click();
  expect(Date.parse((await saved).items[0].expires_at)).toBeGreaterThan(Date.now());
  await expect(page.getByText(/Expires /)).toBeVisible();
});

test('admin creates, edits, grows inventory and archives', async ({ page, request }) => {
  observe(page);
  await page.goto('/admin');
  await page.getByText('Use email instead').click();
  await page.getByLabel('Email', { exact: true }).fill('booking-admin@example.com');
  await page.getByLabel('Password', { exact: true }).fill(password);
  await page.getByLabel('Password', { exact: true }).press('Enter');
  await expect(page.getByText('Open catalogue')).toBeVisible();
  await review(page, 'overview');
  await page.getByText('Manage events').click();
  await expect(page.getByText('Harbour Frequencies')).toBeVisible();
  await review(page, 'admin', widths);
  await page.getByText('Create event').click();
  await review(page, 'create');
  const dialog = page.getByRole('dialog');
  const start = new Date(Date.now() + 7 * 86400000).toISOString().slice(0, 10) + 'T19:45';
  for (const [field, value] of Object.entries({
    Code: 'JAZZ',
    'Event name': 'City Jazz',
    Description: 'An evening of live music.',
    Venue: 'Music Hall',
    City: 'Mumbai',
    'Start time': start,
    'Ticket price': '120.33',
    Capacity: '55',
  }))
    await dialog.getByLabel(field, { exact: true }).fill(value);
  const saved = page.waitForResponse(
    (r) => r.url() === api + '/events' && r.request().method() === 'POST',
  );
  await dialog.getByText('Save event').click();
  const event = await (await saved).json();
  expect(Date.parse(event.starts_at)).toBe(Date.parse(start + '+05:30'));
  const row = page.getByRole('listitem').filter({ hasText: 'City Jazz' });
  await row.getByText('Edit').press('Enter');
  await review(page, 'edit');
  await dialog.getByLabel('Event name').fill('City Jazz Club');
  await dialog.getByText('Save event').click();
  await expect(row.getByText('City Jazz Club')).toBeVisible();
  await page.getByRole('link', { name: 'Inventory' }).click();
  await row.getByText('Add seats').click();
  await review(page, 'inventory');
  await dialog.getByLabel('Seats to add').fill('5');
  await dialog.getByText('Confirm seats').click();
  await page.getByText('60 available / 60 capacity').waitFor();
  const token = await page.evaluate(() => sessionStorage.getItem('scene.session'));
  const get = () =>
    request.get(api + '/events/' + event.id, { headers: { Authorization: 'Bearer ' + token } });
  expect(await (await get()).json()).toMatchObject({
    name: 'City Jazz Club',
    capacity: 60,
    available_seats: 60,
  });
  await page.getByRole('link', { name: 'Manage events' }).click();
  await row.getByText('Archive').click();
  await dialog.getByText('Confirm archive').click();
  await expect(page.getByText('Event archived.')).toBeVisible();
  expect((await get()).status()).toBe(404);
});

async function adminSession(page: Page) {
  await page.goto('/admin');
  await page.getByText('Use email instead').click();
  await page.getByLabel('Email', { exact: true }).fill('booking-admin@example.com');
  await page.getByLabel('Password', { exact: true }).fill(password);
  await page.getByLabel('Password', { exact: true }).press('Enter');
  await expect(page.getByText('Open catalogue')).toBeVisible();
}
const sizes = [320, 360, 390, 430, 768, 1024, 1440, 1920];
test('cinema import, screening setup and city-aware movie discovery', async ({ page }) => {
  test.setTimeout(90000);
  await adminSession(page);
  await page.getByRole('link', { name: 'Movies' }).click({ timeout: 4000 });
  await page.getByText('Load offline collection').click();
  await expect(page.getByText('Interstellar', { exact: true }).first()).toBeVisible();
  await page.getByLabel('IMDb ID or title').fill('tt0816692');
  await page.getByText('Preview OMDb').click();
  await page.getByText('Import movie').click();
  await expect(page.getByRole('status')).toContainText('Saved');
  await review(page, 'films-admin', sizes);
  await page.getByRole('link', { name: 'Cinemas' }).click();
  await expect(page.getByText('PVR Plaza Cinema', { exact: true })).toBeVisible();
  await review(page, 'venues-admin', sizes);
  await page.getByRole('link', { name: 'Screens', exact: true }).click();
  await page.getByLabel('Seat blocks').fill('4,6,4');
  await expect(page.getByText('98 seats')).toBeVisible();
  await review(page, 'layout', sizes);
  await page.getByRole('link', { name: 'Screenings' }).click();
  await page
    .getByLabel('Start time (IST)')
    .fill(new Date(Date.now() + 10 * 86400000).toISOString().slice(0, 10) + 'T16:30');
  await page.getByText('Create screening').click();
  await expect(page.getByRole('status')).toContainText('Saved');
  await page.getByText('Generate week').click();
  await expect(page.getByRole('status')).toContainText('created');
  await review(page, 'schedule', sizes);
  await page.getByText('Customer site', { exact: false }).click();
  await page.getByRole('button', { name: 'Choose city' }).click();
  await page.getByText('Use my location').click();
  await expect(page.getByText(/Choose manually/)).toBeVisible();
  await review(page, 'locate', sizes);
  await page.getByRole('button', { name: 'Mumbai', exact: true }).click();
  await expect(page.getByText('Curated cinema', { exact: true })).toBeVisible();
  await review(page, 'cinema-home', sizes);
  await page.getByRole('navigation', { name: 'Main' }).getByText('Movies').click();
  await expect(page.getByText('Interstellar', { exact: true }).first()).toBeVisible();
  await review(page, 'collection', sizes);
  await page.getByText('Interstellar', { exact: true }).first().click();
  await expect(page.getByText('Christopher Nolan')).toBeVisible();
  await review(page, 'film', sizes);
  await page.route('https://www.youtube-nocookie.com/**', (r) =>
    r.fulfill({ contentType: 'text/html', body: 'Offline player fixture' }),
  );
  await page.getByText('Watch trailer').click();
  await expect(page.locator('iframe')).toHaveAttribute('src', /zSWdZVtXT7E/);
  await review(page, 'trailer', [390, 1440]);
  await page.keyboard.press('Escape');
  await expect(page.locator('iframe')).toHaveCount(0);
  await page.getByText('Find showtimes').click();
  await page
    .getByRole('button', { name: /day of/ })
    .last()
    .click();
  await expect(page.getByText('Mumbai', { exact: true }).first()).toBeVisible();
  await review(page, 'times', sizes);
  await page
    .getByRole('link', { name: /Show at/ })
    .first()
    .click();
  await expect(page.getByText('Interstellar', { exact: true }).first()).toBeVisible();
});

async function cinemaDemo(page: Page) {
  await page.goto('/');
  await page.getByText('Try demo').click();
  await page.getByText('Enter demo').click();
  await expect(page.getByText('Demo account', { exact: true })).toBeVisible();
}

test('two customers, seat conflicts, revised price, replay and exact release', async ({
  page,
  browser,
  request,
}) => {
  test.setTimeout(95000);
  const login = await request.post(api + '/auth/login', {
    data: { email: 'booking-admin@example.com', password },
  });
  const headers = { Authorization: 'Bearer ' + (await login.json()).access_token };
  await request.post(api + '/cinema/fixtures', { headers });
  await request.post(api + '/cinema/generate', { headers });
  const d = await (await request.get(api + '/cinema?city=Mumbai', { headers })).json();
  const show = d.shows.find((s: { movie_id: string }) => s.movie_id === 'tt0012349');
  const path = '/events/' + show.id;
  const other = await browser.newPage({
    baseURL: 'http://localhost:5194',
    viewport: { width: 390, height: 850 },
  });
  try {
    for (const customer of [page, other]) {
      await cinemaDemo(customer);
      await customer.goto(path);
      await expect(customer.getByRole('button', { name: /Row A, seat 1,/ })).toBeEnabled({
        timeout: 4000,
      });
    }
    const seat = (p: Page, n: number) =>
      p.getByRole('button', { name: new RegExp('Row A, seat ' + n + ',') });
    const confirm = (p: Page) => p.getByText('Confirm demo booking');
    await review(page, 'auditorium', sizes);
    await seat(other, 1).click();
    await seat(other, 2).click();
    await other.getByText('Continue', { exact: true }).click();
    await seat(page, 1).press('Space');
    await review(page, 'selection', sizes);
    await page.getByText('Continue', { exact: true }).click();
    await review(page, 'checkout-seats', sizes);
    await confirm(page).click();
    await expect(page.getByText('Booking confirmed')).toBeVisible();
    await review(page, 'receipt', sizes);
    await confirm(other).click();
    await expect(other.getByRole('alert')).toContainText('available');
    await expect(seat(other, 1)).toBeDisabled();
    await expect(seat(other, 2)).toHaveAttribute('aria-pressed', 'true');
    await review(other, 'conflict', sizes);
    await other.getByText('Continue', { exact: true }).click();
    expect(
      (await request.put(api + path, { headers, data: { ticket_price: '299.33' } })).ok(),
    ).toBeTruthy();
    await confirm(other).click();
    await expect(other.getByRole('alert')).toContainText('price changed');
    await other.getByText('Continue', { exact: true }).click();
    await expect(other.getByText('Estimated total ₹299.33')).toBeVisible();
    const attempts: { key: string; body: unknown }[] = [];
    await other.route('**/api/events/*/book', async (route) => {
      attempts.push({
        key: route.request().headers()['idempotency-key'],
        body: route.request().postDataJSON(),
      });
      if (attempts.length > 1) return route.continue();
      expect((await route.fetch()).status()).toBe(201);
      await route.abort();
    });
    await confirm(other).click();
    await expect(other.getByText('Retry booking')).toBeVisible();
    await other.reload();
    await other.getByText('Retry booking').click();
    await expect(other.getByRole('status').filter({ hasText: 'Booking confirmed' })).toContainText('A2');
    expect(attempts).toHaveLength(2);
    expect(attempts[0].key).toBeTruthy();
    expect(attempts[0]).toEqual(attempts[1]);
    const saved = history(other);
    await other.getByRole('status').getByText('My Bookings').click();
    const result = await saved;
    expect(result.total).toBe(1);
    expect(result.items[0]).toMatchObject({ seat_labels: ['A2'], total_price: '299.33' });
    await expect(other.getByText(/Seats · A2/)).toBeVisible();
    await review(other, 'ticket', sizes);
    const downloadEvent = other.waitForEvent('download');
    await other.getByRole('button', { name: 'Download ticket' }).click();
    const download = await downloadEvent;
    expect(download.suggestedFilename()).toMatch(/^scene-.*\.pdf$/);
    if (process.env.SCENE_REVIEW) await download.saveAs(process.env.SCENE_REVIEW + '/ticket.pdf');
    await other.getByRole('button', { name: 'View ticket' }).click();
    const ticket = other.getByRole('dialog', { name: 'Digital ticket' });
    await expect(ticket).toContainText('₹299.33');
    await expect(ticket).toContainText('A2');
    await expect(ticket.getByRole('img', { name: /QR code/ })).toBeVisible();
    await other.evaluate(() => {
      window.print = () => {
        document.title = 'Print requested';
      };
    });
    await ticket.getByRole('button', { name: 'Print ticket' }).click();
    await expect(other).toHaveTitle('Print requested');
    if (process.env.SCENE_REVIEW)
      await other.pdf({ path: process.env.SCENE_REVIEW + '/ticket-print.pdf' });
    await review(other, 'digital-ticket', [390, 1440]);
    await ticket.getByRole('button', { name: 'Close' }).click();

    await other.getByText('Cancel booking').click();
    await other.getByText('Confirm cancellation').click();
    await expect(other.getByText('Cancelled', { exact: true })).toBeVisible();
    await other.getByRole('button', { name: 'View ticket' }).click();
    await expect(ticket.locator('article')).toHaveAttribute('data-status', 'cancelled');
    await expect(ticket).toContainText('Not valid for admission');
    await review(other, 'cancelled-ticket', [390, 1440]);
    await ticket.getByRole('button', { name: 'Close' }).click();

    await expect(other.getByText(/A2/)).toBeVisible();
    await other.goto(path);
    await expect(seat(other, 1)).toBeDisabled();
    await expect(seat(other, 2)).toBeEnabled();
    const occupied = (await (await request.get(api + path, { headers })).json()).seating.seats.filter(
      (s: { booked: boolean }) => s.booked,
    );
    expect(occupied.map((s: { label: string }) => s.label)).toEqual(['A1']);
    expect(
      (
        await request.post(api + path + '/book', { headers, data: { tickets: show.capacity - 1 } })
      ).status(),
    ).toBe(201);
    await other.getByText('Refresh seats').click();
    await expect(seat(other, 2)).toBeDisabled();
    await expect(other.getByText('Sold out', { exact: true }).first()).toBeVisible();
    await review(other, 'sold', sizes);
  } finally {
    await other.close();
  }
});

test('season, administrator access and Bengaluru discovery', async ({ page, request }) => {
  test.setTimeout(90000);
  await page.goto('/');
  await page.getByText('Admin sign in', { exact: true }).click({ timeout: 3500 });
  await review(page, 'admin-login', sizes);
  await page.getByLabel('Email', { exact: true }).fill('booking-admin@example.com');
  await page.getByLabel('Password', { exact: true }).fill(password);
  await page.getByLabel('Password', { exact: true }).press('Enter');
  await expect(page.getByText('Active cinemas')).toBeVisible();
  await expect(page.getByText('Confirmed reservation value')).toBeVisible();
  await page.getByLabel('Booking period').selectOption('7');
  await expect(page.getByText('Active cinemas')).toBeVisible();
  await review(page, 'analytics', [390, 1440]);
  await review(page, 'operations', sizes);
  const login = await request.post(api + '/auth/login', {
    data: { email: 'booking-admin@example.com', password },
  });
  const headers = { Authorization: 'Bearer ' + (await login.json()).access_token };
  expect((await request.post(api + '/cinema/season', { headers })).ok()).toBeTruthy();
  expect((await request.post(api + '/cinema/generate', { headers })).ok()).toBeTruthy();
  await page.getByText('Customer site', { exact: false }).click();
  await expect(page.getByRole('button', { name: 'Choose city' })).toContainText('Bengaluru');
  await page.getByLabel('Next feature').click();
  await page.getByLabel('Previous feature').click();
  await review(page, 'season', sizes);
  await page.getByRole('button', { name: 'Choose city' }).click();
  await expect(page.getByText(/currently serves Bengaluru/)).toBeVisible();
  await page.keyboard.press('Escape');
  await page.getByText('Explore film').click();
  await expect(page.getByRole('heading', { name: 'Avengers: Doomsday' }).first()).toBeVisible();
  await review(page, 'season-details', sizes);
  await page.getByText('Find showtimes').click();
  await expect(page.getByLabel('Time of day')).toBeVisible();
  await review(page, 'season-times', sizes);
});

test('location stays temporary and never treats an outside fix as Bengaluru', async ({
  page,
  context,
}) => {
  await context.grantPermissions(['geolocation']);
  await context.setGeolocation({ latitude: 19.076, longitude: 72.8777, accuracy: 30 });
  await cinemaDemo(page);
  await page.getByRole('button', { name: 'Choose city' }).click();
  await page.getByText('Use my location').click();
  await expect(page.getByText(/outside our Bengaluru/)).toBeVisible();
  await context.setGeolocation({ latitude: 12.9716, longitude: 77.5946, accuracy: 30 });
  await page.getByText('Use my location').click();
  await page.getByText('Use Bengaluru').click();
  expect(await page.evaluate(() => JSON.stringify(localStorage))).not.toContain('12.9716');
});
