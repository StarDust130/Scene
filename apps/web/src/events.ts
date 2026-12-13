import { useEffect, useState } from 'react';
import { ApiError, apiRequest } from './auth';

export const categories = ['movie', 'concert', 'comedy', 'sports', 'conference', 'theatre'] as const;

export type SceneEvent = {
  id: string;
  code: string;
  name: string;
  description: string;
  venue: string;
  city: string;
  category: typeof categories[number];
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
  dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Kolkata',
});

export function useEventsResource<T>(path: string, token: string, version: number, onUnauthorized?: () => void) {
  type Result = { data: T; error?: undefined } | { data?: undefined; error: string };
  const [state, setState] = useState<{ path: string; token: string; version: number; result: Result }>();
  useEffect(() => {
    let live = true;
    apiRequest<T>(path, token).then(
      data => { if (live) setState({ path, token, version, result: { data } }); },
      (error: unknown) => {
        if (!live) return;
        if (onUnauthorized && error instanceof ApiError && error.status === 401) {
          onUnauthorized();
          return;
        }
        setState({ path, token, version, result: {
          error: error instanceof Error ? error.message : 'Unable to load events.',
        } });
      },
    );
    return () => { live = false; };
  }, [path, token, version, onUnauthorized]);
  return state?.path === path && state.token === token && state.version === version ? state.result : undefined;
}
