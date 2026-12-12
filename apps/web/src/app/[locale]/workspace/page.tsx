import Link from "next/link";
import { notFound } from "next/navigation";
import { Arrow, RadarMark } from "@/components/brand";
import { isLocale, messages } from "@/lib/i18n";
import { requireAccount } from "@/lib/session";

type Props = { params: Promise<{ locale: string }> };

export async function generateMetadata({ params }: Props) {
  const { locale } = await params;
  return isLocale(locale) ? { title: messages[locale].workspace } : {};
}

export default async function Workspace({ params }: Props) {
  const { locale } = await params;
  if (!isLocale(locale)) notFound();
  const account = await requireAccount(locale);
  const copy = messages[locale];
  return (
    <>
      <div className="workspace-intro">
        <p className="eyebrow">{copy.overview}</p>
        <h1>{copy.workspaceHello.replace("{name}", () => account.name)}</h1>
        <p>{copy.workspaceIntro}</p>
      </div>
      <section className="empty-radar" aria-labelledby="empty-title">
        <RadarMark className="empty-mark" />
        <div>
          <h2 id="empty-title">{copy.emptyTitle}</h2>
          <p>{copy.emptyText}</p>
          <Link className="text-action" href={`/${locale}/workspace/settings`}>{copy.settings}<Arrow /></Link>
        </div>
      </section>
    </>
  );
}
