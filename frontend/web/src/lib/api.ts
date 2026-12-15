/**
 * Server-side data access for the SMS JSON layer.
 *
 * Every call runs on the Next.js server and forwards the incoming request's
 * cookies to Flask, so the HttpOnly session cookie is never read by client
 * JavaScript. Flask decides authorization; a 403 here means Flask refused.
 */
import { cookies, headers } from "next/headers";
import { redirect } from "next/navigation";

const BACKEND = process.env.SMS_BACKEND_URL ?? "http://127.0.0.1:5001";

// In production the backend sets REQUIRE_HTTPS and rejects a plain-http request
// with 400 unless a trusted edge proxy forwards X-Forwarded-Proto: https. So a
// production deployment must either set SMS_BACKEND_URL to an https origin, or
// place both services behind a proxy that adds that header. The http default
// is for local development only.

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function request<T>(path: string): Promise<T> {
  const cookieHeader = (await cookies()).toString();
  const incoming = await headers();
  const response = await fetch(`${BACKEND}/api${path}`, {
    headers: {
      cookie: cookieHeader,
      accept: "application/json",
      // Forwarded so Flask's session UA-binding check still matches.
      "user-agent": incoming.get("user-agent") ?? "sms-next",
    },
    // Authenticated data must never be cached or shared between users.
    cache: "no-store",
  });
  if (!response.ok) {
    throw new ApiError(response.status, `GET /api${path} -> ${response.status}`);
  }
  return (await response.json()) as T;
}

/** Send viewers with an expired session to login; preserve role denials. */
export async function apiGet<T>(path: string): Promise<T> {
  try {
    return await request<T>(path);
  } catch (error) {
    if (error instanceof ApiError && error.status === 403) {
      if (path === "/session") redirect("/login");

      try {
        await request("/session");
      } catch (sessionError) {
        if (sessionError instanceof ApiError && sessionError.status === 403) {
          redirect("/login");
        }
      }
    }
    throw error;
  }
}

export { request as apiGetRaw };
