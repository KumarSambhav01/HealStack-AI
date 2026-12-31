import type { NextConfig } from "next";

const BACKEND_URL = process.env.BACKEND_URL ?? "http://127.0.0.1:8000";

const nextConfig: NextConfig = {
  agentRules: false,
  // The project root, so Next.js never picks up files from parent folders.
  turbopack: { root: __dirname },

  // The browser only ever talks to this server, which passes API requests on.
  // That way the login cookie stays on one address, and only one address has
  // to be reachable. The backend needs its trailing slashes kept.
  skipTrailingSlashRedirect: true,
  rewrites: async () => [
    { source: "/api/v1/:path*/", destination: `${BACKEND_URL}/api/v1/:path*/` },
    { source: "/api/v1/:path*", destination: `${BACKEND_URL}/api/v1/:path*` },
  ],
  // No other site may show these pages in a frame, or learn their addresses.
  headers: async () => [
    {
      source: "/:path*",
      headers: [
        { key: "X-Frame-Options", value: "DENY" },
        { key: "X-Content-Type-Options", value: "nosniff" },
        { key: "Referrer-Policy", value: "same-origin" },
      ],
    },
  ],
  poweredByHeader: false,
  experimental: {
    // Checking a restarted container or writing a summary takes a while.
    proxyTimeout: 180_000,
  },
};

export default nextConfig;
