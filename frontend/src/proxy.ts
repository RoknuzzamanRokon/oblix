import { NextResponse, type NextRequest } from "next/server";

// Optimistic check only: real authorization happens in the FastAPI backend on every call.
const SESSION_COOKIE = "oblix_session";

export function proxy(request: NextRequest) {
  const { pathname, search } = request.nextUrl;
  const hasSession = request.cookies.has(SESSION_COOKIE);

  if (pathname === "/login") {
    return NextResponse.next();
  }
  if (!hasSession) {
    const url = request.nextUrl.clone();
    url.pathname = "/login";
    url.search = pathname === "/" ? "" : `?next=${encodeURIComponent(pathname + search)}`;
    return NextResponse.redirect(url);
  }
  return NextResponse.next();
}

export const config = {
  // Everything except the API proxy, Next internals and static icons.
  matcher: ["/((?!api/|_next/|icon\\.svg|favicon\\.ico).*)"],
};
