import '@testing-library/jest-dom/vitest';
import { cleanup, render, screen, waitFor } from '@testing-library/react';
import { afterEach, expect, test, vi } from 'vitest';
import { apiRequest } from './auth';
import { useEventsResource } from './events';

vi.mock('./auth', async () => {
  const actual = await vi.importActual<typeof import('./auth')>('./auth');
  return { ...actual, apiRequest: vi.fn() };
});

const path = '/cinema?discovery=true';

function Catalogue() {
  const result = useEventsResource<{ label: string }>(path, 'token', 1);
  if (!result) return <p>loading</p>;
  if (result.data) return <p>{result.data.label}</p>;
  return <p>{result.error}</p>;
}

afterEach(() => {
  cleanup();
  sessionStorage.clear();
  vi.mocked(apiRequest).mockReset();
});

test('ignores expired catalogue cache while a fresh request is pending', () => {
  sessionStorage.setItem(
    'scene.catalogue.v2.' + path,
    JSON.stringify({ savedAt: Date.now() - 6 * 60 * 1000, data: { label: 'stale' } }),
  );
  vi.mocked(apiRequest).mockReturnValue(new Promise(() => {}));

  render(<Catalogue />);

  expect(screen.getByText('loading')).toBeVisible();
  expect(screen.queryByText('stale')).toBeNull();
});

test('uses a recent catalogue cache until the request finishes', async () => {
  sessionStorage.setItem(
    'scene.catalogue.v2.' + path,
    JSON.stringify({ savedAt: Date.now(), data: { label: 'cached' } }),
  );
  vi.mocked(apiRequest).mockResolvedValue({ label: 'fresh' });

  render(<Catalogue />);

  expect(screen.getByText('cached')).toBeVisible();
  await waitFor(() => expect(screen.getByText('fresh')).toBeVisible());
});
