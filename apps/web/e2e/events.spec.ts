import { expect, test } from './mocks';

const event = {
  id: 'evt',
  poster_url: null,
  banner_url: null,
  code: 'JAZZ',
  name: 'Midnight Jazz',
  venue: 'Harbour Hall',
  city: 'Mumbai',
  description: 'A simulated evening of jazz.',
  category: 'concert',
  starts_at: '2030-01-01T12:00:00Z',
  ticket_price: '125.50',
  capacity: 40,
  available_seats: 0,
  is_simulated: true,
};

test.beforeEach(async ({ page }) => {
  const claims = Buffer.from(JSON.stringify({ exp: Math.floor(Date.now() / 1000) + 60 })).toString(
    'base64url',
  );
  await page.addInitScript(
    (token) => sessionStorage.setItem('scene.session', token),
    `test.${claims}.test`,
  );
});

test('customer can filter the catalogue and open a sold-out event on mobile', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.route('**/api/auth/me', (route) =>
    route.fulfill({ json: { id: 'guest', email: null, name: 'Guest', role: 'customer' } }),
  );
  let unavailable = true;
  await page.route('**/api/events/search?*', async (route) => {
    const url = new URL(route.request().url());
    const search = url.searchParams.get('name');
    if (unavailable) {
      await new Promise((resolve) => setTimeout(resolve, 300));
      return route.fulfill({ status: 503, json: { error: { message: 'Catalogue unavailable.' } } });
    }
    const items = search === 'missing' ? [] : [event];
    return route.fulfill({ json: { items, total: items.length, limit: 12, offset: 0 } });
  });
  await page.route('**/api/events/evt', (route) => route.fulfill({ json: event }));
  await page.goto('/');
  await expect(page.getByRole('status', { name: 'Loading events' })).toBeVisible();
  await expect(page.getByText('Catalogue unavailable.')).toBeVisible();
  unavailable = false;
  await page.getByRole('button', { name: 'Retry' }).click();
  await expect(page.getByText('Sold out')).toBeVisible();
  await page.getByLabel('Search events').fill('missing');
  await page.getByLabel('Search events').press('Enter');
  await expect(page.getByText('No events match your filters.')).toBeVisible();
  await page.getByLabel('Search events').fill('jazz');
  await page.getByRole('button', { name: 'Filters', exact: true }).click();
  await page.getByLabel('City', { exact: true }).fill('Mumbai');
  await page.getByRole('button', { name: 'Apply filters' }).click();
  await page.getByRole('link', { name: 'Midnight Jazz' }).click();
  await expect(page.getByText(event.description)).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
});

test('administrator can create, edit, add seats and archive', async ({ page }) => {
  await page.route('**/api/auth/me', (route) =>
    route.fulfill({ json: { id: 'admin', email: 'admin@example.com', name: 'Admin', role: 'admin' } }),
  );
  let current: typeof event | null = null;
  await page.route('**/api/events**', async (route) => {
    const request = route.request();
    const path = new URL(request.url()).pathname;
    if (path.endsWith('/search')) {
      return route.fulfill({ json: { items: current ? [current] : [], total: current ? 1 : 0 } });
    }
    if (request.method() === 'DELETE') {
      current = null;
      return route.fulfill({ status: 204 });
    }
    const body = request.postDataJSON();
    if (path.endsWith('/add-seats') && current) {
      current = { ...current, capacity: current.capacity + body.seats, available_seats: body.seats };
    } else {
      current = { ...event, ...body };
    }
    return route.fulfill({ json: current });
  });
  await page.goto('/admin');
  await page.getByRole('link', { name: 'Manage events' }).click({ timeout: 5000 });
  await page.getByRole('button', { name: 'Create event' }).click();
  for (const [label, value] of Object.entries({
    Code: 'JAZZ',
    'Event name': 'Midnight Jazz',
    Description: event.description,
    Venue: event.venue,
    City: event.city,
    'Start time': '2030-01-01T19:00',
    'Ticket price': '125.50',
    Capacity: '40',
  })) {
    await page
      .locator('form')
      .filter({ has: page.getByRole('button', { name: 'Save event' }) })
      .getByLabel(label, { exact: true })
      .fill(value);
  }
  await page.getByRole('button', { name: 'Save event' }).click();
  await expect(page.getByText('Midnight Jazz')).toBeVisible();
  await page.getByRole('button', { name: 'Edit' }).click();
  await page.getByLabel('Event name').fill('Evening Jazz');
  await page.getByRole('button', { name: 'Save event' }).click();
  await expect(page.getByText('Evening Jazz')).toBeVisible();
  await page.getByRole('button', { name: 'Add seats' }).click();
  await expect(page.getByRole('dialog', { name: 'Increase capacity' })).toContainText('Evening Jazz');
  await page.getByLabel('Seats to add').fill('5');
  await page.getByRole('button', { name: 'Confirm seats' }).click();
  await expect(page.getByText('5 available / 45 capacity')).toBeVisible();
  await page.getByRole('button', { name: 'Archive', exact: true }).click();
  await expect(page.getByText('Archive Evening Jazz?')).toBeVisible();
  await page.getByRole('button', { name: 'Confirm archive' }).click();
  await expect(page.getByText('Event archived.')).toBeVisible();
});

test('choose Bengaluru, persist it and navigate to movies and account', async ({ page }) => {
  const unexpected: string[] = [];
  await page.route('**/api/**', (route) => {
    const { pathname, searchParams } = new URL(route.request().url());
    if (pathname === '/api/auth/me')
      return route.fulfill({
        json: { id: 'guest', name: 'Guest', role: 'customer', email: 'guest@example.com' },
      });
    if (pathname.endsWith('/status')) return route.fulfill({ json: { enabled: false } });
    if (pathname === '/api/cinema')
      return route.fulfill({ json: { movies: [], shows: [], cinemas: [], screens: [] } });
    if (pathname === '/api/events/search') {
      const items =
        searchParams.get('category') === 'movie'
          ? []
          : [{ ...event, poster_url: null, banner_url: null }];
      return route.fulfill({
        json: { items, total: items.length, limit: Number(searchParams.get('limit')), offset: 0 },
      });
    }
    unexpected.push(pathname);
    return route.abort();
  });
  await page.goto('/');
  await page.getByRole('button', { name: 'Choose city' }).click({ timeout: 5000 });
  await expect(page.getByRole('heading', { name: 'Hello, Bengaluru!' })).toBeVisible();
  await expect(page.getByLabel('Find a city')).toHaveCount(0);
  await page.getByRole('button', { name: 'Explore Bengaluru' }).click();
  await expect.poll(() => page.evaluate(() => localStorage.getItem('scene.browse'))).toBe('Bengaluru');
  await page.reload();
  await expect(page.getByRole('button', { name: 'Choose city' })).toContainText('Bengaluru');
  const request = page.waitForRequest((req) => req.url().includes('category=movie'));
  await page.getByRole('link', { name: 'Movies', exact: true }).first().click();
  expect(new URL((await request).url()).searchParams.get('city')).toBe('Bengaluru');
  await expect(page.getByText('No events match your filters.')).toBeVisible();
  await page.getByRole('link', { name: 'Account' }).click();
  await expect(page.getByRole('main').getByText('guest@example.com')).toBeVisible();
  expect(unexpected).toEqual([]);
});

test('featured event opens checkout and search validates ranges before updating the URL', async ({
  page,
}) => {
  await page.route('**/api/auth/me', (route) =>
    route.fulfill({ json: { id: 'sample', role: 'customer', name: 'Example', email: null } }),
  );
  const show = { ...event, available_seats: 10, poster_url: null, banner_url: null };
  await page.route('**/api/events/search?*', (route) =>
    route.fulfill({ json: { items: [show], total: 1, limit: 12, offset: 0 } }),
  );
  await page.route('**/api/events/evt', (route) => route.fulfill({ json: show }));
  await page.goto('/');
  await page.getByRole('link', { name: 'View event' }).click({ timeout: 5000 });
  await expect(page.getByLabel('Tickets')).toBeVisible();
  await page.goBack();
  await page.getByRole('button', { name: 'Filters', exact: true }).click();
  await page.getByLabel('Minimum price').fill('200');
  await page.getByLabel('Maximum price').fill('150');
  await page.getByText('Apply filters').click();
  await expect(page.getByRole('alert')).toContainText('Minimum price');
  await page.getByLabel('Minimum price').fill('10');
  await page.getByText('Apply filters').click();
  await expect(page).toHaveURL(/min_price=10/);
  await page.getByRole('link', { name: event.name }).click();
  await page.getByText('Back to events').click();
  await expect(page).toHaveURL(/max_price=150/);
});

test('mobile checkout shortcut brings quantity into view without covering it', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 640 });
  await page.route('**/api/auth/me', (route) =>
    route.fulfill({ json: { name: 'Guest', id: 'guest', email: null, role: 'customer' } }),
  );
  await page.route('**/api/events/evt', (route) =>
    route.fulfill({
      json: {
        ...event,
        available_seats: 4,
        name: 'Long title '.repeat(14),
        venue: 'A'.repeat(150),
        description: 'Details '.repeat(400),
        poster_url: null,
        banner_url: null,
      },
    }),
  );
  await page.goto('/events/evt');
  await page.getByRole('link', { name: 'Select tickets' }).click({ timeout: 5000 });
  await expect(page.getByLabel('Tickets')).toBeInViewport();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(320);
  await page.getByRole('button', { name: 'Add ticket' }).click();
  await expect(page.getByText('Estimated total ₹251.00')).toBeVisible();
});

test('interrupted catalogue recovers with keyboard retry', async ({ page }) => {
  let resume!: () => void;
  const delay = new Promise<void>((resolve) => {
    resume = resolve;
  });
  let offline = true;
  await page.route('**/api/auth/me', (route) =>
    route.fulfill({ json: { name: 'Guest', id: 'guest', email: null, role: 'customer' } }),
  );
  await page.route('**/api/events/search?*', async (route) => {
    await delay;
    return offline
      ? route.abort('internetdisconnected')
      : route.fulfill({ json: { items: [], total: 0, limit: 12, offset: 0 } });
  });
  await page.goto('/');
  await expect(page.getByRole('status', { name: 'Loading events' })).toBeVisible();
  if (process.env.SCENE_REVIEW)
    await page.screenshot({ path: process.env.SCENE_REVIEW + '/loading.jpg' });
  resume();
  await expect(page.getByRole('alert')).toContainText('Check your connection');
  if (process.env.SCENE_REVIEW)
    await page.screenshot({ path: process.env.SCENE_REVIEW + '/offline.jpg' });
  offline = false;
  await page.getByText('Retry').press('Enter');
  await expect(page.getByText('No events match your filters.')).toBeVisible();
});
