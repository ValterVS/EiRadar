import { notFound } from "next/navigation";
import { Brand } from "@/components/brand";
import { Logout, WorkspaceNav } from "@/components/workspace-nav";
import { isLocale, messages } from "@/lib/i18n";
import { requireAccount } from "@/lib/session";

export default async function WorkspaceLayout({ children, params }: {
  children: React.ReactNode;
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  if (!isLocale(locale)) notFound();
  const account = await requireAccount(locale);
  const copy = messages[locale];
  return (
    <div className="workspace-shell">
      <header className="workspace-header">
        <div className="frame workspace-header-row">
          <Brand locale={locale} />
          <span className="workspace-name">{copy.workspace}</span>
          <Logout locale={locale} />
        </div>
      </header>
      <div className="frame workspace-grid">
        <aside className="workspace-sidebar">
          <WorkspaceNav locale={locale} />
          <div className="sidebar-account">
            <span className="account-initial" aria-hidden="true">{Array.from(account.name)[0]?.toLocaleUpperCase(locale)}</span>
            <span>{account.name}</span>
          </div>
        </aside>
        <main id="conteudo" className="workspace-main" tabIndex={-1}>{children}</main>
      </div>
    </div>
  );
}
