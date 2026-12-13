import { test as base, expect } from '@playwright/test';

const test = base.extend({
  page: async ({ page }, provide) => {
    const unexpected: string[] = [];
    await page.route('**/api/**', (route) => {
      const path = new URL(route.request().url()).pathname;
      if (path === '/api/cinema/analytics')
        return route.fulfill({
          json: {
            today: '2026-12-13',
            totals: { confirmed: 0, tickets: 0, cancelled: 0, value: '0' },
            demo: { bookings: 0, tickets: 0, value: '0' },
            inventory: { events: 0, screenings: 0, capacity: 0, available: 0, blocked: 0, cinemas: 0 },
            activity: [],
            movies: [],
            categories: [],
            recent: [],
          },
        });
      if (path === '/api/cinema')
        return route.fulfill({ json: { movies: [], shows: [], cinemas: [], screens: [] } });
      if (path === '/api/auth/phone/status' || path === '/api/auth/demo/status')
        return route.fulfill({ json: { enabled: false } });
      unexpected.push(path);
      return route.abort();
    });
    await provide(page);
    expect(unexpected).toEqual([]);
  },
});
export { expect, test };
