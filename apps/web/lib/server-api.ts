import "server-only";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import type { LanguageCode } from "@ai-study/shared";
import { SESSION_COOKIE } from "./session-cookie";

const API_INTERNAL_URL = process.env.API_INTERNAL_URL ?? "http://localhost:8000";

/**
 * GET from the API on the web server, with the visitor's session cookie.
 * 404 → null (the page shows "not found"); 401 → back to the login page.
 * Reads cookies, so callers must sit inside a <Suspense> boundary.
 */
export async function serverGet<T>(path: string, locale: LanguageCode): Promise<T | null> {
  const token = (await cookies()).get(SESSION_COOKIE)?.value;
  if (!token) redirect(`/${locale}/login`);

  const response = await fetch(`${API_INTERNAL_URL}/api/v1${path}`, {
    headers: { cookie: `${SESSION_COOKIE}=${token}` },
    cache: "no-store",
  });
  if (response.status === 401) redirect(`/${locale}/login`);
  if (response.status === 404 || response.status === 422) return null;
  if (!response.ok) throw new Error(`API answered ${response.status} for ${path}`);
  return (await response.json()) as T;
}
