import { NextResponse, type NextRequest } from "next/server";
import { isLocale } from "@/lib/i18n";

export function proxy(request: NextRequest) {
  const choice = request.cookies.get("eiradar_locale")?.value;
  const locale = isLocale(choice) ? choice : "pt-BR";
  const target = request.nextUrl.clone();
  target.pathname = `/${locale}`;
  return NextResponse.redirect(target);
}

export const config = { matcher: ["/"] };
