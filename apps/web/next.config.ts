import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // The shared package ships TypeScript sources; let Next compile them.
  transpilePackages: ["@ai-study/shared"],
  cacheComponents: true,
  partialPrefetching: true,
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
