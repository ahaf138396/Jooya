import { buildUrl } from "./config";
import { readApiErrorMessage } from "./errors";

export type TokenPair = {
  access_token: string;
  refresh_token: string;
  token_type: string;
  must_change_password: boolean;
};

const REFRESH_TOKEN_STORAGE_KEY = "jooya.refresh_token";
const AUTH_STATE_CHANGE_EVENT = "jooya:auth-state-change";

let accessTokenMemory: string | null = null;
let passwordChangeRequired = false;
let refreshInFlight: Promise<string | null> | null = null;

type AuthStateChangeDetail = {
  isAuthenticated: boolean;
};

function emitAuthStateChange(isAuthenticated: boolean) {
  if (typeof window === "undefined") return;
  window.dispatchEvent(new CustomEvent<AuthStateChangeDetail>(AUTH_STATE_CHANGE_EVENT, { detail: { isAuthenticated } }));
}

export function subscribeToAuthState(handler: (isAuthenticated: boolean) => void) {
  if (typeof window === "undefined") return () => undefined;

  const listener = (event: Event) => {
    handler(Boolean((event as CustomEvent<AuthStateChangeDetail>).detail?.isAuthenticated));
  };

  window.addEventListener(AUTH_STATE_CHANGE_EVENT, listener);
  return () => window.removeEventListener(AUTH_STATE_CHANGE_EVENT, listener);
}

export function setAccessToken(token: string | null) {
  accessTokenMemory = token;
}

export function getAccessToken() {
  return accessTokenMemory;
}

export function isPasswordChangeRequired() {
  return passwordChangeRequired;
}

export function setRefreshToken(token: string | null) {
  if (typeof window === "undefined") return;
  if (!token) {
    window.localStorage.removeItem(REFRESH_TOKEN_STORAGE_KEY);
    return;
  }
  window.localStorage.setItem(REFRESH_TOKEN_STORAGE_KEY, token);
}

export function getRefreshToken() {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(REFRESH_TOKEN_STORAGE_KEY);
}

export function clearAuthState() {
  setAccessToken(null);
  setRefreshToken(null);
  passwordChangeRequired = false;
  emitAuthStateChange(false);
}

export async function login(username: string, password: string): Promise<TokenPair> {
  const res = await fetch(buildUrl("/api/radar/v1/auth/login"), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
  });
  if (!res.ok) throw new Error(await readApiErrorMessage(res, `Login failed with ${res.status}`));
  const pair = (await res.json()) as TokenPair;
  passwordChangeRequired = pair.must_change_password;
  setAccessToken(pair.access_token);
  setRefreshToken(pair.refresh_token);
  emitAuthStateChange(true);
  return pair;
}

export async function changePassword(currentPassword: string, newPassword: string): Promise<void> {
  const accessToken = getAccessToken();
  const res = await fetch(buildUrl("/api/radar/v1/auth/change-password"), {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}),
    },
    body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
  });
  if (!res.ok) throw new Error(await readApiErrorMessage(res, `Password change failed with ${res.status}`));
}

export async function logout(): Promise<void> {
  try {
    const refreshToken = getRefreshToken();
    if (refreshToken) {
      await fetch(buildUrl("/api/radar/v1/auth/logout"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: refreshToken }),
      });
    }
  } finally {
    clearAuthState();
  }
}

export async function refreshAccessToken(): Promise<string | null> {
  if (refreshInFlight) return refreshInFlight;

  refreshInFlight = (async () => {
    const refreshToken = getRefreshToken();
    if (!refreshToken) {
      clearAuthState();
      return null;
    }

    let res: Response;
    try {
      res = await fetch(buildUrl("/api/radar/v1/auth/refresh"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: refreshToken }),
      });
    } catch {
      clearAuthState();
      return null;
    }

    if (!res.ok) {
      clearAuthState();
      return null;
    }

    const pair = (await res.json()) as TokenPair;
    passwordChangeRequired = pair.must_change_password;
    setAccessToken(pair.access_token);
    setRefreshToken(pair.refresh_token);
    emitAuthStateChange(true);
    return pair.access_token;
  })();

  try {
    return await refreshInFlight;
  } finally {
    refreshInFlight = null;
  }
}
