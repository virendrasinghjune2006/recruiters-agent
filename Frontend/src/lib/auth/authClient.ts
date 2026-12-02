import { API_BASE_URL } from "../../config/api";

/**
 * Auth bootstrap client — the ONE place that talks to /api/auth over
 * plain fetch instead of hooks/queries.ts.
 *
 * Exemption (documented deviation from the agents handbook): session
 * bootstrapping must work before any screen mounts and must run
 * inside apiFetch's 401-retry path, so it lives below the query hook
 * layer. Everything else keeps going through hooks/queries.ts.
 *
 * Token policy (plan §4): the access JWT lives in MEMORY only (never
 * localStorage/sessionStorage). Session restore = refresh cookie
 * (HttpOnly, SameSite=Lax) → POST /api/auth/refresh on page load.
 */

export interface SessionUser {
  id: number;
  email: string;
  name: string | null;
  is_admin: boolean;
  scopes: string[];
}

interface SessionResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: SessionUser;
}

// ------------------------------------------------------------------
// In-memory access token storage
// ------------------------------------------------------------------

let accessToken: string | null = null;

// Refresh-token rotation is one-time use. Several API calls can receive a
// 401 at the same time when the access token expires, so they must share one
// refresh request instead of racing with the same HttpOnly refresh cookie.
let refreshInFlight: Promise<SessionUser | null> | null = null;

export function getAccessToken(): string | null {
  return accessToken;
}

export function setAccessToken(token: string): void {
  accessToken = token;
}

export function clearAccessToken(): void {
  accessToken = null;
}

// ------------------------------------------------------------------
// Unauthorized callback (registered by AuthProvider)
// ------------------------------------------------------------------

type UnauthorizedHandler = () => void;
let onUnauthorized: UnauthorizedHandler | null = null;

export function setUnauthorizedHandler(handler: UnauthorizedHandler): void {
  onUnauthorized = handler;
}

function handleUnauthorized(): void {
  clearAccessToken();
  if (onUnauthorized) onUnauthorized();
}

// ------------------------------------------------------------------
// Raw request helper (error messages only; rich mapping stays in lib/api)
// ------------------------------------------------------------------

async function readError(res: Response): Promise<string> {
  try {
    const body = (await res.json()) as { detail?: unknown };
    if (typeof body.detail === "string") return body.detail;
  } catch {
    /* non-JSON error body */
  }
  return `${res.status} request failed`;
}

async function sessionCall(
  path: string,
  body?: unknown,
): Promise<SessionUser | null> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      method: "POST",
      headers: body !== undefined ? { "Content-Type": "application/json" } : undefined,
      body: body !== undefined ? JSON.stringify(body) : undefined,
      credentials: "include",
    });
  } catch {
    return null; // network-level: treat as not-authenticated
  }

  if (!response.ok) {
    if (response.status === 401) handleUnauthorized();
    return null;
  }

  const data = (await response.json()) as SessionResponse;
  setAccessToken(data.access_token);
  return data.user;
}

/** Session restore on page load. Returns user, or null when anon. */
export function refreshSession(): Promise<SessionUser | null> {
  if (refreshInFlight) return refreshInFlight;

  const request = sessionCall("/api/auth/refresh");
  const refreshPromise = request.finally(() => {
    // Only clear the current request. This protects against a future
    // refresh starting before this cleanup callback runs.
    if (refreshInFlight === refreshPromise) refreshInFlight = null;
  });

  refreshInFlight = refreshPromise;
  return refreshPromise;
}

/** Returns an error message string on failure, null on success. */
export async function loginRequest(
  email: string,
  password: string,
): Promise<string | null> {
  return rawLogin("/api/auth/login", { email, password });
}

async function rawLogin(
  path: string,
  body: unknown,
): Promise<string | null> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
      credentials: "include",
    });
  } catch {
    return "Can't reach the backend";
  }

  if (!response.ok) {
    if (response.status === 401) handleUnauthorized();
    return await readError(response);
  }

  const data = (await response.json()) as SessionResponse;
  setAccessToken(data.access_token);
  currentUser = data.user;
  return null;
}

/** Last successful login/register user (AuthProvider reads this). */
let currentUser: SessionUser | null = null;

export function takeCurrentUser(): SessionUser | null {
  const user = currentUser;
  currentUser = null;
  return user;
}

/** Registration via an admin invitation. Same shape as login. */
export async function registerRequest(
  inviteToken: string,
  email: string,
  password: string,
  name?: string,
): Promise<string | null> {
  const attempt = await rawLogin("/api/auth/register", {
    invite_token: inviteToken,
    email,
    password,
    name: name || undefined,
  });
  return attempt;
}

/** Idempotent logout: revokes + clears the cookie. */
export async function logoutRequest(): Promise<void> {
  try {
    await fetch(`${API_BASE_URL}/api/auth/logout`, {
      method: "POST",
      credentials: "include",
    });
  } catch {
    /* best effort — the cookie expires server-side anyway */
  }
}
