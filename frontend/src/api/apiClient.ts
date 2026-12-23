/** Central HTTP client for SiteLedger.
 *  Reads the token from sessionStorage and injects the Authorization header.
 *  All auth API calls go through authApi.ts; other modules use this client. */

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000';

export const TOKEN_KEY = 'sl_access_token';

// --- token helpers -----------------------------------------------------------

export function getToken(): string | null {
  return sessionStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string): void {
  sessionStorage.setItem(TOKEN_KEY, token);
}

export function clearToken(): void {
  sessionStorage.removeItem(TOKEN_KEY);
  invalidateApiCache();
}

// --- fetch wrapper -----------------------------------------------------------

interface RequestOptions extends RequestInit {
  auth?: boolean; // default true: inject Bearer header
  cacheResponse?: boolean;
  cacheTtlMs?: number;
}

interface CacheEntry<T = unknown> {
  data: T;
  expiresAt: number;
}

const responseCache = new Map<string, CacheEntry>();
const inFlightRequests = new Map<string, Promise<unknown>>();

export function invalidateApiCache(): void {
  responseCache.clear();
  inFlightRequests.clear();
}

export async function apiFetch<T>(
  path: string,
  options: RequestOptions = {}
): Promise<T> {
  const {
    auth = true,
    headers: extraHeaders = {},
    cacheResponse = true,
    cacheTtlMs = 30_000,
    ...rest
  } = options;

  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(extraHeaders as Record<string, string>),
  };

  if (auth) {
    const token = getToken();
    if (token) {
      headers['Authorization'] = 'Bearer ' + token;
    }
  }

  const method = (rest.method ?? 'GET').toUpperCase();
  const cacheable = method === 'GET' && cacheResponse;
  const cacheKey = `${getToken() ?? ''}:${API_BASE}${path}`;

  if (cacheable) {
    const cached = responseCache.get(cacheKey);
    if (cached && cached.expiresAt > Date.now()) {
      return cached.data as T;
    }

    const inFlight = inFlightRequests.get(cacheKey);
    if (inFlight) return inFlight as Promise<T>;
  }

  const request = (async () => {
    const response = await fetch(API_BASE + path, { headers, ...rest });

    if (!response.ok) {
      // Try to surface the backend detail message
      let detail = 'Request failed';
      try {
        const body = await response.json() as { detail?: string };
        if (body.detail) detail = body.detail;
      } catch {
        // ignore parse errors
      }
      const err = new ApiError(detail, response.status);
      throw err;
    }

    // 204 No Content
    if (response.status === 204) return undefined as T;

    return response.json() as Promise<T>;
  })();

  if (cacheable) {
    inFlightRequests.set(cacheKey, request);
  }

  try {
    const result = await request;
    if (cacheable) {
      responseCache.set(cacheKey, {
        data: result,
        expiresAt: Date.now() + cacheTtlMs,
      });
    } else if (method !== 'GET') {
      invalidateApiCache();
    }
    return result;
  } finally {
    inFlightRequests.delete(cacheKey);
  }
}

// --- ApiError ----------------------------------------------------------------

export class ApiError extends Error {
  readonly status: number;
  constructor(message: string, status: number) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}
