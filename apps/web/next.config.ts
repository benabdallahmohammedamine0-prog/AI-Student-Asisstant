import type { NextConfig } from "next";

// Server-side only. The browser always calls /api/v1 on the web origin; Next.js
// forwards it to FastAPI, so the session cookie is first-party and no API URL or
// CORS setup is exposed to the client.
const API_INTERNAL_URL = process.env.API_INTERNAL_URL ?? "http://localhost:8000";

const nextConfig: NextConfig = {
  // The shared package ships TypeScript sources; let Next compile them.
  transpilePackages: ["@ai-study/shared"],
  cacheComponents: true,
  partialPrefetching: true,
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
