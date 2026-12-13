import { clearSession, getToken } from '../auth/session';

// Override with EXPO_PUBLIC_API_URL in .env when running on a device/emulator,
// where "localhost" refers to the phone itself, not the dev machine.
export const API_BASE_URL = 'https://fooddata-cbafdme0cactdvew.denmarkeast-01.azurewebsites.net';
//process.env.EXPO_PUBLIC_API_URL ?? 'http://localhost:5242';

// Every request carries the session token; the API answers 401 without a valid one.
function authHeaders(): Record<string, string> {
  const token = getToken();
  return token ? { Authorization: `Bearer ${token}` } : {};
}

async function handleResponse<T>(response: Response): Promise<T> {
  if (response.status === 401 && getToken()) {
    // The session expired or was revoked: sign out, which shows the sign-in screen
    await clearSession();
    throw new Error('Du er blevet logget ud. Log ind igen.');
  }
  if (!response.ok) {
    throw new Error(`Request failed (${response.status})`);
  }
  return (await response.json()) as T;
}

export async function getJson<T>(
  path: string,
  params: Record<string, string>,
  signal?: AbortSignal,
): Promise<T> {
  const query = Object.entries(params)
    .map(([key, value]) => `${encodeURIComponent(key)}=${encodeURIComponent(value)}`)
    .join('&');
  const response = await fetch(`${API_BASE_URL}${path}?${query}`, {
    signal,
    headers: authHeaders(),
  });
  return handleResponse<T>(response);
}

export async function postJson<T>(path: string, body: unknown): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json', ...authHeaders() },
    body: JSON.stringify(body),
  });
  return handleResponse<T>(response);
}
