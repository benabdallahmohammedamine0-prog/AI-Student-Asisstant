/** Request header carrying the nonce from proxy.ts to the root layout. */
export const NONCE_HEADER = "x-nonce";

/**
 * Content-Security-Policy of the pages (spec §10.1, ADR 0019). Scripts are the strict
 * part: only those carrying this response's nonce run, plus the chunks they load.
 * Injected HTML (from a PDF, an AI answer or a diagram) cannot run code, call another
 * site or post a form to one.
 */
export function contentSecurityPolicy(nonce: string): string {
  const dev = process.env.NODE_ENV === "development";
  return [
    "default-src 'self'",
    // 'unsafe-eval': React's development build only.
    `script-src 'self' 'nonce-${nonce}' 'strict-dynamic'${dev ? " 'unsafe-eval'" : ""}`,
    "worker-src 'self'", // pdf.js
    // Inline styles stay allowed: Mermaid and markmap put <style> inside their SVG, and
    // server-rendered style="" attributes cannot carry a nonce.
    "style-src 'self' 'unsafe-inline'",
    "img-src 'self' data: blob:",
    "font-src 'self' data:", // data: fonts embedded in PDFs
    `connect-src 'self'${dev ? " ws: wss:" : ""}`,
    "frame-src 'none'",
    "object-src 'none'",
    "base-uri 'none'",
    "form-action 'self'",
    "frame-ancestors 'none'",
  ].join("; ");
}
