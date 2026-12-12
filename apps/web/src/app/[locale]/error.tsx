"use client";

import { usePathname } from "next/navigation";
import { isLocale, messages } from "@/lib/i18n";

export default function LocalError({ reset }: { reset: () => void }) {
  const segment = usePathname().split("/")[1];
  const locale = isLocale(segment) ? segment : "pt-BR";
  return (
    <main className="frame error-page" id="conteudo">
      <h1>{messages[locale].unavailable}</h1>
      <button className="button" type="button" onClick={reset}>
        {locale === "en" ? "Try again" : "Tentar novamente"}
      </button>
    </main>
  );
}
