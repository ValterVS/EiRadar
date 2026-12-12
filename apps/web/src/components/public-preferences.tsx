"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { rememberPreference } from "@/lib/browser";
import { isTheme, messages, type Locale, type Theme } from "@/lib/i18n";

export function PublicPreferences({ locale, initialTheme }: { locale: Locale; initialTheme: Theme }) {
  const [theme, setTheme] = useState(initialTheme);
  const pathname = usePathname();
  const other = locale === "en" ? "pt-BR" : "en";
  const copy = messages[locale];
  return (
    <div className="public-preferences">
      <Link className="language-link" href={`/${other}${pathname.slice(locale.length + 1)}`}
        hrefLang={other} lang={other} aria-label={copy.otherLanguage}
        onClick={() => rememberPreference("locale", other)}>
        {other === "en" ? "EN" : "PT"}
      </Link>
      <label className="public-theme">
        <span className="sr-only">{copy.theme}</span>
        <select value={theme} onChange={(event) => {
          const value = event.target.value;
          if (isTheme(value)) {
            setTheme(value);
            rememberPreference("theme", value);
          }
        }}>
          <option value="system">{copy.system}</option>
          <option value="light">{copy.light}</option>
          <option value="dark">{copy.dark}</option>
        </select>
      </label>
    </div>
  );
}
