"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { isLocale, messages } from "@/lib/i18n";

export default function LocalNotFound() {
  const segment = usePathname().split("/")[1];
  const locale = isLocale(segment) ? segment : "pt-BR";
  return (
    <main className="frame error-page" id="conteudo" tabIndex={-1}>
      <h1>{messages[locale].notFound}</h1>
      <Link className="button" href={`/${locale}`}>EiRadar</Link>
    </main>
  );
}
