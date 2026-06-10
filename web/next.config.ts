import path from "node:path";
import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // livekit-server-sdk is a server-only dependency; keep it out of the client bundle.
  serverExternalPackages: ["livekit-server-sdk"],
  // This is a monorepo (/agent + /web); pin the trace root to /web so Next doesn't
  // walk up to an unrelated parent lockfile.
  outputFileTracingRoot: path.join(__dirname),
};

export default nextConfig;
