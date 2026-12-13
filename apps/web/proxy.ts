import { NextResponse, type NextRequest } from "next/server";
import { defaultLocale, isLocale, locales, LOCALE_COOKIE } from "./i18n/config";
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

/**
 * Redirect locale-less URLs ("/", "/courses") to a localised one ("/fr", "/fr/courses").
 * Priority: explicit choice (cookie) > browser Accept-Language > French.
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

export function proxy(request: NextRequest) {
  const { pathname } = request.nextUrl;
  const [, first, section = ""] = pathname.split("/");

  if (!(locales as readonly string[]).includes(first)) {
    request.nextUrl.pathname = `/${pickLocale(request)}${pathname === "/" ? "" : pathname}`;
    return NextResponse.redirect(request.nextUrl);
  }

  // Optimistic check only: is there a session cookie at all? The page itself asks
  // the API whether the session is valid (lib/auth.ts) before showing anything.
  if (!PUBLIC_SECTIONS.has(section) && !request.cookies.has(SESSION_COOKIE)) {
    const login = new URL(`/${first}/login`, request.url);
    login.searchParams.set("next", pathname);
    return NextResponse.redirect(login);
  }
}

export const config = {
  // Skip Next internals, API routes and files with an extension (favicon.ico, images…).
  matcher: ["/((?!_next|api|.*\\..*).*)"],
};
