import "server-only";
import { cache } from "react";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import type { LanguageCode } from "@ai-study/shared";
import { SESSION_COOKIE } from "./session-cookie";

const API_INTERNAL_URL = process.env.API_INTERNAL_URL ?? "http://localhost:8000";

export interface CurrentUser {
  id: string;
  email: string;
  display_name: string | null;
  ui_language: LanguageCode;
  summary_language: LanguageCode;
  theme: "light" | "dark" | "system";
}

/**
 * Data Access Layer: the only place the web server asks who the user is.
 * The backend validates the session; `cache` dedupes calls within one request.
 * Reads cookies, so callers must sit inside a <Suspense> boundary (Cache Components).
 */
export const getCurrentUser = cache(async (): Promise<CurrentUser | null> => {
  const token = (await cookies()).get(SESSION_COOKIE)?.value;
  if (!token) return null;

  const response = await fetch(`${API_INTERNAL_URL}/api/v1/auth/me`, {
    headers: { cookie: `${SESSION_COOKIE}=${token}` },
    cache: "no-store",
  });
  if (response.status === 401) return null;
  if (!response.ok) throw new Error(`Auth API answered ${response.status}`);
  return (await response.json()) as CurrentUser;
});

export async function requireUser(locale: LanguageCode): Promise<CurrentUser> {
  const user = await getCurrentUser();
  if (!user) redirect(`/${locale}/login`);
  return user;
}

export function firstName(user: CurrentUser): string {
  return user.display_name?.trim() || user.email.split("@")[0];
}
