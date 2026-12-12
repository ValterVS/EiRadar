import type { Metadata } from "next";
import { cookies } from "next/headers";
import { notFound } from "next/navigation";
import { isLocale, isTheme, messages } from "@/lib/i18n";
import "@fontsource-variable/geist/index.css";
import "@fontsource-variable/geist-mono/index.css";
import "../globals.css";

type LayoutProps = { params: Promise<{ locale: string }>; children: React.ReactNode };

export async function generateMetadata({ params }: LayoutProps): Promise<Metadata> {
  const { locale } = await params;
  if (!isLocale(locale)) return {};
  return {
    title: { default: messages[locale].meta, template: "%s · EiRadar" },
    description: messages[locale].description,
    icons: { icon: "/eiradar.svg" },
    alternates: { languages: { "pt-BR": "/pt-BR", en: "/en" } },
  };
}

export default async function LocaleLayout({ children, params }: LayoutProps) {
  const { locale } = await params;
  if (!isLocale(locale)) notFound();
  const choice = (await cookies()).get("eiradar_theme")?.value;
  const theme = isTheme(choice) ? choice : "system";
  return (
    <html lang={locale} data-theme={theme}>
      <body>
        <a className="skip-link" href="#conteudo">{messages[locale].skip}</a>
        {children}
      </body>
    </html>
  );
}
