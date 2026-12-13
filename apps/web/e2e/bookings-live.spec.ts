import { randomUUID } from 'node:crypto';
import { expect, test } from '@playwright/test';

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
        code: fixture, name: fixture, venue: 'Test Hall', city: 'Pune',
        description: 'Browser integration fixture.', category: 'concert', ticket_price: '125.50',
        starts_at: new Date(Date.now() + 3 * 86400000).toISOString(), capacity: 10,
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
    await page.getByLabel('Email', { exact: true }).fill(email);
    await page.getByLabel('Password', { exact: true }).fill(password);
    await page.getByRole('button', { name: 'Sign in', exact: true }).click();
    await page.getByLabel('Search events').fill(fixture);
    await page.getByRole('button', { name: 'Apply filters' }).click();
    await page.getByRole('link', { name: fixture, exact: true }).click();
    await page.getByLabel('Tickets').fill('3');
    await expect(page.getByText('Estimated total ₹376.50')).toBeVisible();
    await page.getByRole('button', { name: 'Confirm demo booking' }).click();
    await expect(page.getByText('Booking confirmed')).toBeVisible();
    await expect(page.getByText('7 seats available')).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);

    const updated = await request.put(api + '/events/' + event.id, {
      headers: admin, data: { ticket_price: '220.00' },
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
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
  });
}
