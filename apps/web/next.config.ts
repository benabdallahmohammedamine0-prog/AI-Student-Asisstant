import type { NextConfig } from "next";

// Server-side only. The browser always calls /api/v1 on the web origin; Next.js
// forwards it to FastAPI, so the session cookie is first-party and no API URL or
// CORS setup is exposed to the client.
const API_INTERNAL_URL = process.env.API_INTERNAL_URL ?? "http://localhost:8000";

// Sent on every response (spec §10.1). Pages get a stricter Content-Security-Policy with
// a nonce from proxy.ts; this one covers what the proxy skips (files, /api rewrites).
const securityHeaders = [
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "X-Frame-Options", value: "DENY" },
  {
    key: "Content-Security-Policy",
    value: "frame-ancestors 'none'; base-uri 'self'; object-src 'none'",
  },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
  ...(process.env.NODE_ENV === "production"
    ? [{ key: "Strict-Transport-Security", value: "max-age=31536000; includeSubDomains" }]
    : []),
];

const nextConfig: NextConfig = {
  poweredByHeader: false,
  async headers() {
    return [{ source: "/:path*", headers: securityHeaders }];
  },
  // The shared package ships TypeScript sources; let Next compile them.
  transpilePackages: ["@ai-study/shared"],
  cacheComponents: true,
  partialPrefetching: true,
  experimental: {
    // Because proxy.ts exists, Next.js buffers request bodies and cuts them at 10 MB
    // by default, which broke PDF uploads above 10 MB through /api/v1 (the API then
    // gets a truncated body and the request fails). Match the API's MAX_UPLOAD_MB (50)
    // plus room for the multipart envelope. Production behind Caddy sends /api/*
    // straight to the API and never hits this path.
    proxyClientMaxBodySize: "52mb",
  },
  async rewrites() {
    return [{ source: "/api/v1/:path*", destination: `${API_INTERNAL_URL}/api/v1/:path*` }];
  },
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
