import type { NextConfig } from "next";

/**
 * Same-origin backend-for-frontend.
 *
 * The browser only ever talks to Next.js on one origin. Requests that belong
 * to Flask are rewritten to it server-side, so the Flask session cookie stays
 * first-party, HttpOnly and SameSite=Strict, and CSRF tokens remain valid.
 * No token is ever exposed to client JavaScript or localStorage.
 *
 * Routed to Flask, unchanged:
 *   /api/*       read-only JSON (frontend/integration/api.py)
 *   /login, /logout, /mfa/*, /change-password, /step-up
 *   every original workspace route, so every mutation and every sensitive
 *   confirmation still runs through its reviewed, CSRF-protected Flask form.
 *   /static/*    original CSS, JS and the local Khmer fonts
 */
const BACKEND = process.env.SMS_BACKEND_URL ?? "http://127.0.0.1:5001";

const FLASK_PATHS = [
  "/",
  "/health",
  "/api/:path*",
  "/static/:path*",
  "/login",
  "/logout",
  "/dashboard",
  "/mfa/:path*",
  "/change-password",
  "/step-up",
  "/admin/:path*",
  "/teacher/:path*",
  "/student/:path*",
  "/parent/:path*",
  "/portal/:path*",
];

const config: NextConfig = {
  ...(process.env.NEXT_STANDALONE === "1" ? { output: "standalone" } : {}),
  poweredByHeader: false,
  reactStrictMode: true,
  // The proxy decides nothing about access; Flask enforces every rule.
  async rewrites() {
    return {
      // Next.js pages under /app win; everything else falls through to Flask.
      beforeFiles: [],
      afterFiles: [],
      fallback: FLASK_PATHS.map((source) => ({
        source,
        destination: `${BACKEND}${source}`,
      })),
    };
  },
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "X-Frame-Options", value: "DENY" },
          { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
          // Defense in depth for Next.js-rendered pages. Flask sets its own CSP
          // on the pages it serves; this covers the ones Next.js renders.
          // 'unsafe-inline' is required by Next.js's inline bootstrap/styles.
          {
            key: "Content-Security-Policy",
            value: [
              "default-src 'self'",
              "script-src 'self' 'unsafe-inline'",
              "style-src 'self' 'unsafe-inline'",
              "img-src 'self' data:",
              "font-src 'self'",
              "connect-src 'self'",
              "base-uri 'none'",
              "form-action 'self'",
              "frame-ancestors 'none'",
              "object-src 'none'",
            ].join("; "),
          },
        ],
      },
    ];
  },
};

export default config;
