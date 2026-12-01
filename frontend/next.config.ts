import type { NextConfig } from "next";

// The browser talks to the FastAPI service directly, so it must be allowed as a connect target.
const apiOrigin = (() => {
  const configured = process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/$/, "") || "http://127.0.0.1:8000";
  try {
    return new URL(configured).origin;
  } catch {
    return configured;
  }
})();

const isDev = process.env.NODE_ENV !== "production";

// Next.js injects small inline bootstrap scripts, hence 'unsafe-inline' for scripts; everything is
// still limited to this site and the API (no third-party scripts, frames, plugins or form targets).
// The development server additionally needs 'unsafe-eval' for fast refresh.
const contentSecurityPolicy = [
  "default-src 'self'",
  `script-src 'self' 'unsafe-inline'${isDev ? " 'unsafe-eval'" : ""}`,
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data: blob:",
  "font-src 'self' data:",
  `connect-src 'self' ${apiOrigin}${isDev ? " ws: wss:" : ""}`,
  "worker-src 'self' blob:",
  // The paper review screen shows the original uploaded PDF in a frame from a blob: URL.
  "frame-src 'self' blob:",
  "object-src 'none'",
  "base-uri 'self'",
  "form-action 'self'",
  "frame-ancestors 'none'",
].join("; ");

const nextConfig: NextConfig = {
  poweredByHeader: false,
  // Self-contained server bundle for the production image (Dockerfile.prod); no effect on `next dev`.
  output: "standalone",
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          { key: "Content-Security-Policy", value: contentSecurityPolicy },
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "X-Frame-Options", value: "DENY" },
          { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
          { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=(), payment=()" },
        ],
      },
    ];
  },
};

export default nextConfig;
