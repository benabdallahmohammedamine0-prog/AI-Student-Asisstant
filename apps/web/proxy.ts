import { NextResponse, type NextRequest } from "next/server";
import { defaultLocale, isLocale, locales, LOCALE_COOKIE } from "./i18n/config";
import { contentSecurityPolicy, NONCE_HEADER } from "./lib/csp";
import { SESSION_COOKIE } from "./lib/session-cookie";

/** Pages reachable without an account. Everything else under /{lang} needs one. */
const PUBLIC_SECTIONS = new Set([
  "login",
  "register",
  "forgot-password",
  "reset-password",
  "preview",
  "legal",
]);

const API_INTERNAL_URL = process.env.API_INTERNAL_URL ?? "http://localhost:8000";

/** Interface language of the signed-in account, or null (signed out, API unreachable). */
async function accountLocale(request: NextRequest): Promise<string | null> {
  const token = request.cookies.get(SESSION_COOKIE)?.value;
  if (!token) return null;
  try {
    const response = await fetch(`${API_INTERNAL_URL}/api/v1/auth/me`, {
      headers: { cookie: `${SESSION_COOKIE}=${token}` },
      cache: "no-store",
      signal: AbortSignal.timeout(2000),
    });
    if (!response.ok) return null;
    const { ui_language: language } = (await response.json()) as { ui_language?: string };
    return isLocale(language) ? language : null;
  } catch {
    return null;
  }
}

/**
 * Redirect locale-less URLs ("/", "/courses") to a localised one ("/fr", "/fr/courses").
 * Priority: account > choice on this browser (cookie) > Accept-Language > French.
 * Only these URLs ask the API; a URL that names its language is left alone.
 */
function pickLocale(request: NextRequest): string {
  const cookie = request.cookies.get(LOCALE_COOKIE)?.value;
  if (isLocale(cookie)) return cookie;

  const header = request.headers.get("accept-language") ?? "";
  const ranked = header
    .split(",")
    .map((part) => {
      const [tag, q] = part.trim().split(";q=");
      return { lang: tag.toLowerCase().split("-")[0], q: q ? Number(q) : 1 };
    })
    .sort((a, b) => b.q - a.q);
  return ranked.find((r) => isLocale(r.lang))?.lang ?? defaultLocale;
}

export async function proxy(request: NextRequest) {
  const { pathname } = request.nextUrl;
  const [, first, section = ""] = pathname.split("/");

  if (!(locales as readonly string[]).includes(first)) {
    const locale = (await accountLocale(request)) ?? pickLocale(request);
    request.nextUrl.pathname = `/${locale}${pathname === "/" ? "" : pathname}`;
    return NextResponse.redirect(request.nextUrl);
  }

  // Optimistic check only: is there a session cookie at all? The page itself asks
  // the API whether the session is valid (lib/auth.ts) before showing anything.
  if (!PUBLIC_SECTIONS.has(section) && !request.cookies.has(SESSION_COOKIE)) {
    const login = new URL(`/${first}/login`, request.url);
    login.searchParams.set("next", pathname);
    return NextResponse.redirect(login);
  }

  // A fresh nonce per page. Next.js reads it from the request's CSP header and puts it
  // on its own scripts; the root layout puts it on the theme script.
  const nonce = crypto.randomUUID().replaceAll("-", "");
  const policy = contentSecurityPolicy(nonce);
  const headers = new Headers(request.headers);
  headers.set(NONCE_HEADER, nonce);
  headers.set("Content-Security-Policy", policy);
  const response = NextResponse.next({ request: { headers } });
  response.headers.set("Content-Security-Policy", policy);
  return response;
}

export const config = {
  // Skip Next internals, API routes and files with an extension (favicon.ico, images…).
  matcher: ["/((?!_next|api|.*\\..*).*)"],
};
