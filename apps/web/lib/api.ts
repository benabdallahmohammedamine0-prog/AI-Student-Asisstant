/** Browser-side calls to the API, through the same-origin /api/v1 rewrite. */

export type ApiResult<T> = { ok: true; data: T } | { ok: false; code: string; retryAfter?: number };

async function toResult<T>(response: Response): Promise<ApiResult<T>> {
  if (response.ok) {
    const data = response.status === 204 ? undefined : await response.json();
    return { ok: true, data: data as T };
  }
  if (response.status >= 500) return { ok: false, code: "network" };
  if (response.status === 413) return { ok: false, code: "file_too_large" };

  let code = response.status === 422 ? "validation" : "unknown";
  try {
    const payload = await response.json();
    // Our own codes are strings; FastAPI's field validation errors are arrays.
    if (typeof payload?.detail === "string") code = payload.detail;
  } catch {
    // non-JSON error body: keep the default code
  }
  const retryAfter = Number(response.headers.get("retry-after")) || undefined;
  return { ok: false, code, retryAfter };
}

export async function apiRequest<T = unknown>(
  method: "GET" | "POST" | "PUT" | "PATCH" | "DELETE",
  path: string,
  body?: unknown,
  /** keepalive: let the request finish even if the page is left meanwhile. */
  { keepalive = false }: { keepalive?: boolean } = {},
): Promise<ApiResult<T>> {
  try {
    const response = await fetch(`/api/v1${path}`, {
      method,
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
      credentials: "same-origin",
      cache: "no-store",
      keepalive,
    });
    return await toResult<T>(response);
  } catch {
    return { ok: false, code: "network" };
  }
}

export const apiGet = <T>(path: string) => apiRequest<T>("GET", path);
export const apiPost = <T = unknown>(path: string, body?: unknown) =>
  apiRequest<T>("POST", path, body);
export const apiPatch = <T>(path: string, body: unknown) => apiRequest<T>("PATCH", path, body);
export const apiPut = <T>(path: string, body: unknown) => apiRequest<T>("PUT", path, body);
export const apiDelete = <T = void>(path: string) => apiRequest<T>("DELETE", path);

/**
 * Upload a PDF with progress. fetch() cannot report upload progress, so this uses
 * XMLHttpRequest. The browser adds the multipart boundary itself.
 */
export function uploadPdf<T>(
  file: File,
  courseId: string | undefined,
  onProgress: (percent: number) => void,
): Promise<ApiResult<T>> {
  const form = new FormData();
  form.append("file", file);
  if (courseId) form.append("course_id", courseId);

  return new Promise((resolve) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", "/api/v1/documents");
    xhr.withCredentials = true;
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) onProgress(Math.round((event.loaded / event.total) * 100));
    };
    xhr.onerror = () => resolve({ ok: false, code: "network" });
    xhr.onload = () => {
      const response = new Response(xhr.status === 204 ? null : xhr.responseText, {
        status: xhr.status,
        headers: {
          "retry-after": xhr.getResponseHeader("retry-after") ?? "",
        },
      });
      void toResult<T>(response).then(resolve);
    };
    xhr.send(form);
  });
}

/** Only follow same-site relative paths after login (no open redirect). */
export function safeNextPath(next: string | null, fallback: string): string {
  return next && /^\/(?![/\\])/.test(next) ? next : fallback;
}
