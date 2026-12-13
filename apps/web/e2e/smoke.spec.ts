import { expect, test } from '@playwright/test';

test('home page loads', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByRole('heading', { name: 'scene.' })).toBeVisible();
});

test('sign-in, reload and sign-out work on a mobile viewport', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  const token = `test.${Buffer.from(JSON.stringify({ exp: Date.now() / 1000 + 60 })).toString('base64url')}.test`;
  await page.route('**/api/auth/login', (route) => route.fulfill({ json: { access_token: token } }));
  await page.route('**/api/auth/me', (route) => route.fulfill({
    json: { id: 'demo', name: 'Scene Fan', email: 'fan@example.com', role: 'customer' },
  }));
  await page.goto('/admin');
  await page.getByLabel('Email').fill('fan@example.com');
  await page.getByLabel('Password', { exact: true }).fill('example-password');
  await page.getByRole('button', { name: 'Sign in' }).click();
  await expect(page.getByText('Administrator access is required.')).toBeVisible();
  await page.reload();
  await expect(page.getByText('Welcome, Scene Fan')).toBeVisible();
  await page.getByRole('button', { name: 'Sign out' }).click();
  await expect(page.getByRole('button', { name: 'Sign in' })).toBeVisible();
});
