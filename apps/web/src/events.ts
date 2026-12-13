import { useEffect, useState } from 'react';
import { ApiError, apiRequest } from './auth';

export const categories = ['movie', 'concert', 'comedy', 'sports', 'conference', 'theatre'] as const;

export type Chair = {
  id: string;
  row: string;
  number: number;
  label: string;
  block: number;
  booked: boolean;
};
export type SceneEvent = {
  seating?: {
    screen: string;
    movie_id: string;
    language: string;
    presentation: string;
    seats: Chair[];
  } | null;
  id: string;
  code: string;
  name: string;
  description: string;
  venue: string;
  city: string;
  category: (typeof categories)[number];
  starts_at: string;
  ticket_price: string;
  capacity: number;
  available_seats: number;
  is_simulated: boolean;
  poster_url: string | null;
  banner_url: string | null;
};

export type EventPage = { items: SceneEvent[]; total: number };

export const money = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR' });
export const eventTime = new Intl.DateTimeFormat('en-IN', {
  dateStyle: 'medium',
  timeStyle: 'short',
  timeZone: 'Asia/Kolkata',
});

type CachedResource = { savedAt: number; data: unknown };
const resourceCache = new Map<string, CachedResource>();
const catalogueKey = 'scene.catalogue.v2.';
const catalogueLifetime = 5 * 60 * 1000;

function cacheableResource(path: string) {
  return (
    path.startsWith('/cinema?discovery=true') ||
    (path.startsWith('/events/search?') && path.includes('exclude_screenings=true'))
  );
}

function forgetResourceCache(path: string) {
  resourceCache.delete(path);
  try {
    sessionStorage.removeItem(catalogueKey + path);
  } catch {
    // Storage may be unavailable in private browsing or tests.
  }
}

function readResourceCache<T>(path: string) {
  if (!cacheableResource(path)) return undefined;
  let cached = resourceCache.get(path);
  if (!cached) {
    try {
      const saved = sessionStorage.getItem(catalogueKey + path);
      if (saved) cached = JSON.parse(saved) as CachedResource;
    } catch {
      return undefined;
    }
  }
  if (
    !cached ||
    typeof cached.data === 'undefined' ||
    !Number.isFinite(cached.savedAt) ||
    Date.now() - cached.savedAt > catalogueLifetime
  ) {
    if (cached) forgetResourceCache(path);
    return undefined;
  }
  resourceCache.set(path, cached);
  return cached.data as T;
}

function saveResourceCache(path: string, data: unknown) {
  if (!cacheableResource(path)) return;
  const cached = { savedAt: Date.now(), data };
  resourceCache.set(path, cached);
  try {
    sessionStorage.setItem(catalogueKey + path, JSON.stringify(cached));
  } catch {
    // The in-memory cache still speeds up navigation when storage is unavailable.
  }
}

export function useEventsResource<T>(
  path: string,
  token: string,
  version: number,
  onUnauthorized?: () => void,
) {
  type Result = { data: T; error?: undefined } | { data?: undefined; error: string };
  const [state, setState] = useState<{ path: string; token: string; version: number; result: Result }>();
  const cachedData = readResourceCache<T>(path);
  useEffect(() => {
    const controller = new AbortController();
    const initialCache = readResourceCache<T>(path);
    apiRequest<T>(path, token, 'GET', undefined, undefined, controller.signal).then(
      (data) => {
        if (!controller.signal.aborted) {
          saveResourceCache(path, data);
          setState({ path, token, version, result: { data } });
        }
      },
      (error: unknown) => {
        if (controller.signal.aborted) return;
        if (onUnauthorized && error instanceof ApiError && error.status === 401) {
          onUnauthorized();
          return;
        }
        if (initialCache === undefined)
          setState({
            path,
            token,
            version,
            result: {
              error:
                error instanceof ApiError
                  ? error.message
                  : 'Unable to load data. Check your connection and try again.',
            },
          });
      },
    );
    return () => {
      controller.abort();
    };
  }, [path, token, version, onUnauthorized]);
  return state?.path === path && state.token === token && state.version === version
    ? state.result
    : cachedData !== undefined
      ? { data: cachedData }
      : undefined;
}
