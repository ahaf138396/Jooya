// src/api/config.ts

export const getApiBaseUrl = () => {
  if (import.meta.env.DEV) return "";

  const envBase = (import.meta.env.VITE_BASE_URL ?? "").trim();
  if (envBase) {
    const normalized = envBase.replace(/\/+$/, "");
    try {
      const parsed = new URL(normalized);
      const host = parsed.hostname.toLowerCase();
      const isContainerOnlyHost =
        host !== "localhost" &&
        host !== "127.0.0.1" &&
        host !== "::1" &&
        !host.includes(".");

      if (isContainerOnlyHost) return "";
    } catch {
      // Ignore parse error
    }
    return normalized;
  }

  if (typeof window !== "undefined") {
    return window.location.origin.replace(/\/+$/, "");
  }

  return "";
};

const API_BASE_URL = getApiBaseUrl();

export const buildUrl = (path: string) => {
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const finalPath = `${API_BASE_URL}${normalizedPath}`;

  if (!API_BASE_URL) return normalizedPath;

  try {
    return new URL(finalPath, "http://placeholder").href.replace("http://placeholder", "");
  } catch {
    return finalPath;
  }
};