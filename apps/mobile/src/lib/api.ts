/**
 * Calls to the API with the session token (ADR 0015). The token is the same kind of
 * server session as the web cookie: revocable, stored hashed on the server.
 */
import { API_URL } from "./config";

export type ApiResult<T> = { ok: true; data: T } | { ok: false; code: string; status: number };

let token: string | null = null;
let onUnauthorized: (() => void) | null = null;

export function setToken(value: string | null) {
  token = value;
}

/** Called when the server says the session is gone (logout elsewhere, expiry). */
export function setUnauthorizedHandler(handler: (() => void) | null) {
  onUnauthorized = handler;
}

export async function api<T = unknown>(
  method: "GET" | "POST" | "PUT" | "PATCH" | "DELETE",
  path: string,
  body?: unknown,
): Promise<ApiResult<T>> {
  const headers: Record<string, string> = { Accept: "application/json" };
  if (token) headers.Authorization = `Bearer ${token}`;
  const isForm = typeof FormData !== "undefined" && body instanceof FormData;
  if (body !== undefined && !isForm) headers["Content-Type"] = "application/json";
  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : isForm ? (body as FormData) : JSON.stringify(body),
    });
  } catch {
    return { ok: false, code: "network", status: 0 };
  }
  if (response.ok) {
    const data = response.status === 204 ? undefined : await response.json();
    return { ok: true, data: data as T };
  }
  if (response.status === 401 && token) onUnauthorized?.();
  if (response.status >= 500) return { ok: false, code: "network", status: response.status };
  let code = response.status === 413 ? "file_too_large" : "unknown";
  try {
    const payload = await response.json();
    if (typeof payload?.detail === "string") code = payload.detail;
    else if (response.status === 422) code = "validation";
  } catch {
    // non-JSON error body
  }
  return { ok: false, code, status: response.status };
}

export const apiGet = <T>(path: string) => api<T>("GET", path);
export const apiPost = <T>(path: string, body?: unknown) => api<T>("POST", path, body ?? {});
export const apiPut = <T>(path: string, body?: unknown) => api<T>("PUT", path, body ?? {});
/**
 * An authenticated image (a PDF page) as a data URI: <Image> cannot send the session
 * token itself on the web. Null when it cannot be loaded.
 */
export async function apiImage(path: string): Promise<string | null> {
  const headers: Record<string, string> = {};
  if (token) headers.Authorization = `Bearer ${token}`;
  try {
    const response = await fetch(`${API_URL}${path}`, { headers });
    if (!response.ok) {
      if (response.status === 401 && token) onUnauthorized?.();
      return null;
    }
    const blob = await response.blob();
    return await new Promise((resolve) => {
      const reader = new FileReader();
      reader.onload = () => resolve(typeof reader.result === "string" ? reader.result : null);
      reader.onerror = () => resolve(null);
      reader.readAsDataURL(blob);
    });
  } catch {
    return null;
  }
}

export const apiPatch = <T>(path: string, body: unknown) => api<T>("PATCH", path, body);
export const apiDelete = <T = void>(path: string) => api<T>("DELETE", path);
