import '@testing-library/jest-dom/vitest';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, expect, test, vi } from 'vitest';
import App from './App';

const emptyEventPage = { items: [], total: 0, limit: 12, offset: 0 };
function unexpectedRequest(url: string): never {
  throw new Error(`Unexpected mocked API request: ${url}`);
}
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  sessionStorage.clear();
  window.history.replaceState(null, '', '/');
});

test('the frontend foundation renders', () => {
  render(<App />);
  expect(screen.getByRole('heading', { name: 'scene.' })).toBeInTheDocument();
});

test('offers an accessible password login form', async () => {
  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: string) => {
      if (input.endsWith('/api/auth/demo/status')) return Response.json({ enabled: false });
      if (input.endsWith('/api/auth/phone/status')) return Response.json({ enabled: false });
      return unexpectedRequest(input);
    }),
  );
  render(<App />);
  expect(await screen.findByRole('textbox', { name: 'Email' })).toBeRequired();
  expect(screen.getByLabelText('Password')).toHaveAttribute('type', 'password');
  expect(screen.getByRole('button', { name: 'Sign in' })).toBeEnabled();
});

test('shows phone sign-in first when available and keeps email accessible', async () => {
  const fetch = vi.fn(async (input: string) => {
    if (input.endsWith('/api/auth/demo/status')) return Response.json({ enabled: true });
    if (input.endsWith('/api/auth/phone/status')) return Response.json({ enabled: true });
    return unexpectedRequest(input);
  });
  vi.stubGlobal('fetch', fetch);
  render(<App />);
  expect(await screen.findByRole('heading', { name: 'Sign in with your phone' })).toBeVisible();
  expect(screen.getByLabelText('India country code')).toHaveTextContent('+91');
  expect(screen.getByLabelText('Phone number')).toBeRequired();
  fireEvent.click(screen.getByRole('button', { name: 'Use email instead' }));
  expect(screen.getByRole('textbox', { name: 'Email' })).toBeVisible();
});

test('sends and verifies a code without leaving Scene', async () => {
  const fetch = vi.fn(async (url: string) => {
    if (url.endsWith('/api/auth/phone/send')) {
      return Response.json({ challenge_id: 'challenge', resend_after: 60 });
    }
    if (url.endsWith('/api/auth/phone/verify')) {
      const claims = btoa(JSON.stringify({ exp: Math.floor(Date.now() / 1000) + 60 }));
      return Response.json({ access_token: `test.${claims}.test` });
    }
    if (url.endsWith('/api/auth/phone/status')) return Response.json({ enabled: true });
    if (url.endsWith('/api/auth/demo/status')) return Response.json({ enabled: false });
    if (url.endsWith('/api/auth/me'))
      return Response.json({ id: 'demo', name: 'Scene guest', role: 'customer', email: null });
      if(url.includes('/api/cinema?'))return Response.json({movies:[],shows:[],cinemas:[],screens:[]})
    if (url.includes('/api/events/search?')) return Response.json(emptyEventPage);
    return unexpectedRequest(url);
  });
  vi.stubGlobal('fetch', fetch);
  render(<App />);
  fireEvent.change(await screen.findByLabelText('Phone number'), { target: { value: '9876543210' } });
  fireEvent.click(screen.getByRole('button', { name: 'Send SMS code' }));
  fireEvent.change(await screen.findByLabelText('Verification code'), { target: { value: '123456' } });
  expect(screen.getByRole('button', { name: /Resend in/ })).toBeDisabled();
  fireEvent.click(screen.getByRole('button', { name: 'Verify code' }));
  expect(await screen.findByText('Welcome, Scene guest')).toBeVisible();
  expect(window.location.pathname).toBe('/');
});

test('explains how to try the demo when demo mode is enabled', async () => {
  vi.stubGlobal(
    'fetch',
    vi.fn(async (url: string) => {
      if (url.endsWith('/api/auth/demo/status')) return Response.json({ enabled: true });
      if (url.endsWith('/api/auth/phone/status')) return Response.json({ enabled: false });
      return unexpectedRequest(url);
    }),
  );
  render(<App />);
  fireEvent.click(await screen.findByRole('button', { name: 'Try demo' }));
  expect(screen.getByText(/0000000000/)).toBeVisible();
  expect(screen.getByText(/OTP: 000000/)).toBeVisible();
});

test('administrator sign-in opens the demo workspace without credentials', async () => {
  const claims = btoa(JSON.stringify({ exp: Math.floor(Date.now() / 1000) + 120 }));
  const token = `test.${claims}.test`;
  const fetch = vi.fn(async (url: string) => {
    if (url.endsWith('/api/auth/demo/status') || url.endsWith('/api/auth/phone/status'))
      return Response.json({ enabled: false });
    if (url.endsWith('/api/auth/admin-access')) return Response.json({ access_token: token });
    if (url.endsWith('/api/auth/me'))
      return Response.json({
        id: 'admin',
        name: 'Scene Admin',
        email: 'admin@scene.example',
        role: 'admin',
      });
    if (url.includes('/api/')) return Response.json({});
    return unexpectedRequest(url);
  });
  vi.stubGlobal('fetch', fetch);
  render(<App />);
  fireEvent.click(await screen.findByRole('button', { name: 'Admin sign in' }));
  await waitFor(() => expect(window.location.pathname).toBe('/admin'));
  expect(fetch.mock.calls.some(([url]) => String(url).endsWith('/api/auth/admin-access'))).toBe(
    true,
  );
  expect(screen.queryByRole('heading', { name: 'Administrator access' })).toBeNull();
});

test('registration explains password length and masks the password again on switching', async () => {
  vi.stubGlobal(
    'fetch',
    vi.fn(async (url: string) => {
      if (['/phone/status', '/demo/status'].some((path) => url.endsWith(path)))
        return Response.json({ enabled: false });
      return unexpectedRequest(url);
    }),
  );
  render(<App />);
  fireEvent.click(await screen.findByRole('button', { name: 'Create an account' }));
  expect(screen.getByLabelText('Password')).toHaveAccessibleDescription(/12 characters/);
  fireEvent.click(screen.getByRole('button', { name: 'Show password' }));
  expect(screen.getByLabelText('Password')).toHaveAttribute('type', 'text');
  fireEvent.click(screen.getByRole('button', { name: 'Back to sign in' }));
  expect(screen.getByLabelText('Password')).toHaveAttribute('type', 'password');
});

test('a malformed send response never opens verification', async () => {
  vi.stubGlobal(
    'fetch',
    vi.fn(async (url: string) => {
      if (url.endsWith('/phone/send')) return Response.json({ challenge_id: 'bad' });
      if (url.endsWith('/phone/status')) return Response.json({ enabled: true });
      if (url.endsWith('/demo/status')) return Response.json({ enabled: false });
      return unexpectedRequest(url);
    }),
  );
  render(<App />);
  fireEvent.change(await screen.findByLabelText('Phone number'), { target: { value: '9876543210' } });
  fireEvent.click(screen.getByText('Send SMS code'));
  expect(await screen.findByRole('alert')).toHaveTextContent(/could not send/i);
  expect(screen.queryByLabelText('Verification code')).toBeNull();
});

test('never opens a protected route without an account identifier', async () => {
  const claims = btoa(JSON.stringify({ exp: Date.now() / 1000 + 120 }));
  sessionStorage.setItem('scene.session', 'test.' + claims + '.test');
  history.replaceState(null, '', '/account');
  vi.stubGlobal(
    'fetch',
    vi.fn(async (url: string) => {
      if (url.endsWith('/auth/me'))
        return Response.json({ role: 'customer', name: 'Missing identity', email: null });
      if (url.endsWith('/status')) return Response.json({ enabled: false });
      return unexpectedRequest(url);
    }),
  );
  render(<App />);
  expect(await screen.findByRole('alert')).toHaveTextContent('Could not restore your session.');
  expect(screen.queryByText('Your account')).toBeNull();
});

test('a saved session shows the branded loader while the profile is pending', () => {
  sessionStorage.setItem('scene.session', 'pending-session');
  vi.stubGlobal('fetch', vi.fn(() => new Promise<Response>(() => {})));
  const { container } = render(<App />);
  expect(screen.getByRole('status')).toHaveTextContent('Restoring your session');
  expect(container.querySelector('.welcome')).toBeNull();
});
