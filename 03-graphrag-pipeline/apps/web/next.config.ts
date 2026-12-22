import type { NextConfig } from "next";

// Where the Python API runs. Locally that is uvicorn on port 8003; on Vercel it is the API project's URL.
const API_ORIGIN = process.env.API_ORIGIN ?? "http://localhost:8003";

const nextConfig: NextConfig = {
  cacheComponents: true,
  experimental: {
    // A live question runs three model calls; the dev proxy's default 30 s isn't always enough.
    proxyTimeout: 120_000,
  },
  partialPrefetching: true,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
  // The browser only ever talks to this site; /api is forwarded to the backend. The stored-answers demo
  // (NEXT_PUBLIC_STATIC=1) has no backend: it reads public/data instead.
  async rewrites() {
    if (process.env.NEXT_PUBLIC_STATIC === "1") return [];
    return [{ source: "/api/:path*", destination: `${API_ORIGIN}/api/:path*` }];
  },
};

export default nextConfig;
