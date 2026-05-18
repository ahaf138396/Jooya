export type TokenPair = {
  access_token: string;
  refresh_token: string;
  token_type: string;
};

const REFRESH_TOKEN_STORAGE_KEY = "jooya.refresh_token";

let accessTokenMemory: string | null = null;
let refreshInFlight: Promise<string | null> | null = null;

const getApiBaseUrl = () => {
  if (import.meta.env.DEV) return "";
  const envBase = (import.meta.env.VITE_BASE_URL ?? "").trim();
  if (envBase) return envBase.replace(/\/+$/, "");
  return typeof window !== "undefined" ? window.location.origin.replace(/\/+$/, "") : "";
};

const API_BASE_URL = getApiBaseUrl();

const buildUrl = (path: string) => {
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  return `${API_BASE_URL}${normalizedPath}`;
};

export function setAccessToken(token: string | null) {
  accessTokenMemory = token;
}

export function getAccessToken() {
  return accessTokenMemory;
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
}

export async function login(username: string, password: string): Promise<TokenPair> {
  const res = await fetch(buildUrl("/api/radar/v1/auth/login"), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
  });
  if (!res.ok) throw new Error(await res.text() || `Login failed with ${res.status}`);
  const pair = (await res.json()) as TokenPair;
  setAccessToken(pair.access_token);
  setRefreshToken(pair.refresh_token);
  return pair;
}

export async function logout(): Promise<void> {
  const refreshToken = getRefreshToken();
  if (refreshToken) {
    await fetch(buildUrl("/api/radar/v1/auth/logout"), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: refreshToken }),
    });
  }
  clearAuthState();
}

export async function refreshAccessToken(): Promise<string | null> {
  if (refreshInFlight) return refreshInFlight;

  refreshInFlight = (async () => {
    const refreshToken = getRefreshToken();
    if (!refreshToken) {
      clearAuthState();
      return null;
    }

    const res = await fetch(buildUrl("/api/radar/v1/auth/refresh"), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: refreshToken }),
    });

    if (!res.ok) {
      clearAuthState();
      return null;
    }

    const pair = (await res.json()) as TokenPair;
    setAccessToken(pair.access_token);
    setRefreshToken(pair.refresh_token);
    return pair.access_token;
  })();

  try {
    return await refreshInFlight;
  } finally {
    refreshInFlight = null;
  }
}
