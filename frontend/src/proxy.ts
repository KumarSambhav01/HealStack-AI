import { NextResponse, type NextRequest } from "next/server";

/**
 * Only used when the website and the backend run at different services (see
 * docs/DEPLOY-FREE.md). The backend is then reachable for everyone, so each
 * request carries a secret that proves it came through this website, and the
 * address of the visitor. Without BACKEND_SECRET, the rewrites in
 * next.config.ts do the work.
 */
export function proxy(request: NextRequest) {
  const { BACKEND_URL, BACKEND_SECRET } = process.env;
  if (!BACKEND_URL || !BACKEND_SECRET) return NextResponse.next();

  const headers = new Headers(request.headers);
  // "set" also replaces what a visitor may have sent under these names.
  headers.set("x-healstack-secret", BACKEND_SECRET);
  headers.set("x-healstack-visitor", request.headers.get("x-real-ip") ?? "unknown");

  const { pathname, search } = new URL(request.url);
  return NextResponse.rewrite(new URL(pathname + search, BACKEND_URL), {
    request: { headers },
  });
}

export const config = { matcher: "/api/v1/:path*" };
