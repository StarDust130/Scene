import { validate } from './contract';
export type User = {
  id: string;
  name: string;
  email: string | null;
  role: 'customer' | 'admin';
  is_demo?: boolean;
};

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
    public retryAfter = 0,
  ) {
    super(message);
  }
}

export async function authRequest<T>(path: string, body?: object, token?: string): Promise<T> {
  return apiRequest(`/auth/${path}`, token, body ? 'POST' : 'GET', body);
}

export async function apiRequest<T>(
  path: string,
  token?: string,
  method = 'GET',
  body?: object,
  headers?: Record<string, string>,
  signal?: AbortSignal,
): Promise<T> {
  const base = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';
  const timeout = AbortSignal.timeout(path === '/cinema/generate' ? 90000 : 15000);
  const response = await fetch(`${base}/api${path}`, {
    method,
    signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
    headers: {
      ...headers,
      ...(body ? { 'Content-Type': 'application/json' } : {}),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = response.status === 204 ? undefined : await response.json().catch(() => undefined);
  if (!response.ok)
    throw new ApiError(
      response.status,
      typeof data?.error?.message === 'string' ? data.error.message : 'Request failed.',
      Number(response.headers.get('Retry-After')) || 0,
    );
  if (method !== 'DELETE') validate(path, data);
  return data as T;
}
