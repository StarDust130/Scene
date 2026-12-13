import { expect, test } from './mocks';

test('home page loads', async ({ page }) => {
  await page.route('**/api/events/search?*', (route) =>
    route.fulfill({ json: { items: [], total: 0, limit: 12, offset: 0 } }),
  );
  await page.goto('/');
  await expect(page.getByRole('heading', { name: 'scene.' })).toBeVisible();
});

test('sign-in, reload and sign-out work on a mobile viewport', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  const token = `test.${Buffer.from(JSON.stringify({ exp: Date.now() / 1000 + 60 })).toString('base64url')}.test`;
  await page.route('**/api/auth/phone/status', (route) => route.fulfill({ json: { enabled: false } }));
  await page.route('**/api/auth/login', (route) => route.fulfill({ json: { access_token: token } }));
  await page.route('**/api/auth/me', (route) =>
    route.fulfill({
      json: { id: 'demo', name: 'Scene Fan', email: 'fan@example.com', role: 'customer' },
    }),
  );
  await page.goto('/admin');
  await page.getByLabel('Email').fill('fan@example.com');
  await page.getByLabel('Password', { exact: true }).fill('example-password');
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  await expect(page.getByText('Administrator access is required.')).toBeVisible();
  await page.reload();
  await expect(page.getByText('Welcome, Scene Fan')).toBeVisible();
  await page.getByRole('button', { name: 'Sign out' }).click();
  await expect(page.getByRole('button', { name: 'Sign in', exact: true })).toBeVisible();
});

test('native SMS sign-in verifies a code and restores the account', async ({ page, baseURL }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  const token = `test.${Buffer.from(JSON.stringify({ exp: Date.now() / 1000 + 60 })).toString('base64url')}.test`;
  await page.route('**/api/auth/phone/status', (route) => route.fulfill({ json: { enabled: true } }));
  await page.route('**/api/auth/phone/send', (route) => {
    expect(route.request().postDataJSON()).toEqual({ phone: '+919876543210' });
    return route.fulfill({ json: { challenge_id: 'scene-test', resend_after: 60 } });
  });
  await page.route('**/api/auth/phone/verify', (route) => {
    expect(route.request().postDataJSON()).toEqual({ challenge_id: 'scene-test', code: '123456' });
    return route.fulfill({ json: { access_token: token } });
  });
  await page.route('**/api/auth/me', (route) =>
    route.fulfill({
      json: { id: 'demo', name: 'Scene guest', email: null, role: 'customer' },
    }),
  );
  await page.route('**/api/events/search?*', (route) =>
    route.fulfill({ json: { items: [], total: 0, limit: 12, offset: 0 } }),
  );
  await page.goto('/');
  await page.getByLabel('Phone number').fill('9876543210');
  await page.getByRole('button', { name: 'Send SMS code' }).click();
  await expect(page.getByRole('button', { name: /Resend in/ })).toBeDisabled();
  await page.getByLabel('Verification code').fill('123456');
  await page.getByRole('button', { name: 'Verify code' }).click();
  await expect(page.getByText('Welcome, Scene guest')).toBeVisible();
  await expect(page).toHaveURL(`${baseURL}/`);
  await page.reload();
  await expect(page.getByText('Verified phone account')).toBeVisible();
});

test('reviewers can enter a labeled demo account from the phone form without sending SMS', async ({
  page,
}) => {
  const token = `test.${Buffer.from(JSON.stringify({ exp: Date.now() / 1000 + 60 })).toString('base64url')}.test`;
  let smsRequests = 0;
  await page.route('**/api/auth/phone/send', (route) => {
    smsRequests++;
    return route.abort();
  });
  await page.route('**/api/auth/phone/status', (route) => route.fulfill({ json: { enabled: true } }));
  await page.route('**/api/auth/demo/status', (route) => route.fulfill({ json: { enabled: true } }));
  await page.route('**/api/auth/demo', (route) => {
    expect(route.request().postDataJSON()).toEqual({ phone: '0000000000', code: '000000' });
    return route.fulfill({ json: { access_token: token } });
  });
  await page.route('**/api/auth/me', (route) =>
    route.fulfill({
      json: { id: 'demo', name: 'Demo guest', email: null, role: 'customer', is_demo: true },
    }),
  );
  await page.route('**/api/events/search?*', (route) =>
    route.fulfill({ json: { items: [], total: 0, limit: 12, offset: 0 } }),
  );
  await page.goto('/');
  await page.getByLabel('Phone number').fill('0000000000');
  await page.getByRole('button', { name: 'Continue to demo' }).click();
  await page.getByRole('button', { name: 'Enter demo' }).click();
  await expect(page.getByText('Demo account', { exact: true })).toBeVisible();
  expect(smsRequests).toBe(0);
});
