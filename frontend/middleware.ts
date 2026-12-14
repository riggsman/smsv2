export const runtime = "nodejs";

export const config = {
  matcher: ["/((?!api|_next/static|_next/image|favicon.ico|.*\\.png$).*)"],
};

import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

const PUBLIC_PATHS = ["/", "/login", "/register"];

function isPublicPath(pathname: string) {
  return PUBLIC_PATHS.includes(pathname);
}

export function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl;

  if (pathname.startsWith("/api/webhooks")) {
    return NextResponse.next();
  }

  if (isPublicPath(pathname) || pathname.startsWith("/(auth)")) {
    const response = NextResponse.next();
    if (!isPublicPath(pathname)) {
      response.headers.set("X-Robots-Tag", "noindex, nofollow");
    }
    return response;
  }

  const token = request.cookies.get("access_token")?.value;

  if (!token) {
    return NextResponse.redirect(new URL("/login", request.url));
  }

  const locale = request.cookies.get("locale")?.value || "fr";
  const response = NextResponse.next();
  response.headers.set("x-locale", locale);
  response.headers.set("X-Robots-Tag", "noindex, nofollow");
  return response;
}
