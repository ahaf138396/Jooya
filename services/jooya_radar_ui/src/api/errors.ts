type ApiErrorPayload = {
  message?: unknown;
  detail?: unknown;
  error_code?: unknown;
};

function getErrorMessage(payload: unknown): string | null {
  if (typeof payload === "string") {
    const trimmed = payload.trim();
    return trimmed || null;
  }

  if (!payload || typeof payload !== "object") return null;

  const candidate = payload as ApiErrorPayload;
  return getErrorMessage(candidate.message) ?? getErrorMessage(candidate.detail);
}

export async function readApiErrorMessage(response: Response, fallback: string): Promise<string> {
  const text = await response.text();
  if (!text) return fallback;

  try {
    const payload = JSON.parse(text) as unknown;
    return getErrorMessage(payload) ?? text;
  } catch {
    // Fall through to the raw body for non-JSON responses.
  }

  return text;
}
