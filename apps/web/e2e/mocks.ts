import { test as base, expect } from '@playwright/test';

const test = base.extend({
  page: async ({ page }, provide) => {
    const unexpected: string[] = [];
    await page.route('**/api/**', (route) => {
      const path = new URL(route.request().url()).pathname;
      if (path === '/api/cinema/overview') return route.fulfill({ json: { 'Active cinemas': 0 } });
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
