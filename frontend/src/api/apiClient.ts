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
}

// --- fetch wrapper -----------------------------------------------------------

interface RequestOptions extends RequestInit {
  auth?: boolean; // default true: inject Bearer header
}

export async function apiFetch<T>(
  path: string,
  options: RequestOptions = {}
): Promise<T> {
  const { auth = true, headers: extraHeaders = {}, ...rest } = options;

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
