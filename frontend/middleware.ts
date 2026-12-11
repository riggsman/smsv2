export const runtime = "nodejs";

export const config = {
  matcher: ["/((?!api|_next/static|_next/image|favicon.ico|.*\\.png$).*)"],
};

import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

export function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl;

  // Public auth routes
  if (pathname.startsWith("/(auth)") || pathname.startsWith("/login") || pathname.startsWith("/register")) {
    return NextResponse.next();
  }

  // API webhooks are public
  if (pathname.startsWith("/api/webhooks")) {
    return NextResponse.next();
  }

  // Check auth token
  const token = request.cookies.get("access_token")?.value;

  if (!token) {
    return NextResponse.redirect(new URL("/login", request.url));
  }

  // Set locale from cookie or default
  const locale = request.cookies.get("locale")?.value || "fr";
  const response = NextResponse.next();
  response.headers.set("x-locale", locale);
  return response;
}
