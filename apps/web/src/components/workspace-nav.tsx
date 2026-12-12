"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { accountRequest, navigateAfterAccountChange } from "@/lib/browser";
import { evidenceCopy } from "@/lib/evidence-copy";
import { messages, type Locale } from "@/lib/i18n";
import { FormMessage } from "./form-parts";

export function WorkspaceNav({ locale }: { locale: Locale }) {
  const pathname = usePathname();
  const copy = messages[locale];
  const base = `/${locale}/workspace`;
  const evidence = evidenceCopy(locale);
  return (
    <nav className="workspace-nav" aria-label={copy.nav}>
      {[[base, copy.overview], [`${base}/evidence`, evidence.evidence],
        [`${base}/sources`, evidence.sources], [`${base}/imports`, evidence.imports],
        [`${base}/settings`, copy.settings]].map(([path, label]) => (
        <Link key={path} href={path} aria-current={pathname === path || (path !== base && pathname.startsWith(`${path}/`)) ? "page" : undefined}>
          {label}
        </Link>
      ))}
    </nav>
  );
}

export function Logout({ locale }: { locale: Locale }) {
  const copy = messages[locale];
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string>();
  return (
    <div className="logout">
      <button className="button button-quiet" type="button" disabled={pending} onClick={async () => {
        setPending(true);
        setError(undefined);
        const result = await accountRequest<void>("auth/logout", "POST", {}, locale);
        if (result.error) {
          setError(result.error);
          setPending(false);
        } else {
          navigateAfterAccountChange(`/${locale}/login`);
        }
      }}>{pending ? copy.pending : copy.logout}</button>
      <FormMessage error={error} />
    </div>
  );
}
