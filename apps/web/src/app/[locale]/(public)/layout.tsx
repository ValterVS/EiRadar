import Link from "next/link";
import { cookies } from "next/headers";
import { notFound } from "next/navigation";
import { Brand } from "@/components/brand";
import { PublicPreferences } from "@/components/public-preferences";
import { isLocale, isTheme, messages } from "@/lib/i18n";

export default async function PublicLayout({ children, params }: {
  children: React.ReactNode;
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  if (!isLocale(locale)) notFound();
  const copy = messages[locale];
  const theme = (await cookies()).get("eiradar_theme")?.value;
  const base = `/${locale}`;
  return (
    <>
      <header className="site-header">
        <div className="frame public-header">
          <Brand locale={locale} />
          <nav className="public-nav" aria-label={copy.nav}>
            <Link href={`${base}#metodo`}>{copy.how}</Link>
            <Link href={`${base}#criterios`}>{copy.principles}</Link>
            <Link className="mobile-register" href={`${base}/register`}>{copy.register}</Link>
          </nav>
          <div className="header-actions">
            <PublicPreferences locale={locale} initialTheme={isTheme(theme) ? theme : "system"} />
            <Link className="header-login" href={`${base}/login`}>{copy.login}</Link>
            <Link className="button button-small" href={`${base}/register`}>{copy.register}</Link>
          </div>
        </div>
      </header>
      {children}
      <footer className="site-footer">
        <div className="frame footer-row">
          <Brand locale={locale} />
          <p>{copy.footer}</p>
        </div>
      </footer>
    </>
  );
}
