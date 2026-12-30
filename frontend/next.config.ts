import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Keep local development from generating untracked agent instructions.
  agentRules: false,
  experimental: { agentUpgrade: false },
};

export default nextConfig;
