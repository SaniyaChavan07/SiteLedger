import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError, apiFetch, clearToken, getToken, setToken, TOKEN_KEY } from '../api/apiClient';

describe('Token helpers', () => {
  beforeEach(() => sessionStorage.clear());
  afterEach(() => sessionStorage.clear());

  it('setToken stores the token', () => {
    setToken('abc');
    expect(sessionStorage.getItem(TOKEN_KEY)).toBe('abc');
  });

  it('getToken returns stored token', () => {
    sessionStorage.setItem(TOKEN_KEY, 'xyz');
    expect(getToken()).toBe('xyz');
  });

  it('getToken returns null when nothing stored', () => {
    expect(getToken()).toBeNull();
  });

  it('clearToken removes the token', () => {
    setToken('abc');
    clearToken();
    expect(getToken()).toBeNull();
  });
});

describe('apiFetch', () => {
  beforeEach(() => {
    sessionStorage.clear();
    vi.stubGlobal('fetch', vi.fn());
  });
  afterEach(() => {
    vi.unstubAllGlobals();
    sessionStorage.clear();
  });

  it('injects Authorization header when token exists', async () => {
    setToken('test-token');
    const mockFetch = vi.mocked(fetch);
    mockFetch.mockResolvedValueOnce(
      new Response(JSON.stringify({ ok: true }), { status: 200 })
    );
    await apiFetch('/test');
    const [, init] = mockFetch.mock.calls[0];
    const headers = init?.headers as Record<string, string>;
    expect(headers['Authorization']).toBe('Bearer test-token');
  });

  it('does not inject Authorization when auth=false', async () => {
    setToken('test-token');
    const mockFetch = vi.mocked(fetch);
    mockFetch.mockResolvedValueOnce(
      new Response(JSON.stringify({}), { status: 200 })
    );
    await apiFetch('/test', { auth: false });
    const [, init] = mockFetch.mock.calls[0];
    const headers = init?.headers as Record<string, string>;
    expect(headers['Authorization']).toBeUndefined();
  });

  it('throws ApiError with status on non-ok response', async () => {
    vi.mocked(fetch).mockResolvedValueOnce(
      new Response(JSON.stringify({ detail: 'Invalid credentials' }), { status: 401 })
    );
    await expect(apiFetch('/test', { auth: false })).rejects.toMatchObject({
      name: 'ApiError',
      status: 401,
      message: 'Invalid credentials',
    });
  });

  it('ApiError carries the status code', () => {
    const err = new ApiError('Not found', 404);
    expect(err.status).toBe(404);
    expect(err.message).toBe('Not found');
    expect(err.name).toBe('ApiError');
  });
});
