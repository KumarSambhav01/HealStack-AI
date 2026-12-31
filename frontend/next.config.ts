import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  agentRules: false,
  // The project root, so Next.js never picks up files from parent folders.
  turbopack: { root: __dirname },
};

export default nextConfig;
