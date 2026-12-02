import type { NextConfig } from "next";

// All browser calls go to same-origin /api/* and are proxied to FastAPI, so the admin
// session cookie stays first-party and no CORS configuration is needed.
const backendUrl = process.env.OBLIX_BACKEND_URL ?? "http://127.0.0.1:8000";

const nextConfig: NextConfig = {
  poweredByHeader: false,
  reactStrictMode: true,
  experimental: {
    // The /api rewrite gives up after 30 s by default; a supplier search can take up to the
    // connection timeout (90 s). On the server nginx sends /api straight to FastAPI.
    proxyTimeout: 180_000,
  },
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${backendUrl}/api/:path*` }];
  },
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          { key: "X-Frame-Options", value: "DENY" },
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "Referrer-Policy", value: "same-origin" },
        ],
      },
    ];
  },
};

export default nextConfig;
