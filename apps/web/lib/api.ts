/** Browser-side calls to the API, through the same-origin /api/v1 rewrite. */

export type ApiResult<T> = { ok: true; data: T } | { ok: false; code: string; retryAfter?: number };

export async function apiPost<T = unknown>(path: string, body?: unknown): Promise<ApiResult<T>> {
  let response: Response;
  try {
    response = await fetch(`/api/v1${path}`, {
      method: "POST",
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
      credentials: "same-origin",
    });
  } catch {
    return { ok: false, code: "network" };
  }

  if (response.ok) {
    const data = response.status === 204 ? undefined : await response.json();
    return { ok: true, data: data as T };
  }
  if (response.status >= 500) return { ok: false, code: "network" };
  if (response.status === 422) return { ok: false, code: "validation" };

  let code = "unknown";
  try {
    const payload = await response.json();
    if (typeof payload?.detail === "string") code = payload.detail;
  } catch {
    // non-JSON error body: keep "unknown"
  }
  const retryAfter = Number(response.headers.get("retry-after")) || undefined;
  return { ok: false, code, retryAfter };
}

/** Only follow same-site relative paths after login (no open redirect). */
export function safeNextPath(next: string | null, fallback: string): string {
  return next && /^\/(?![/\\])/.test(next) ? next : fallback;
}
