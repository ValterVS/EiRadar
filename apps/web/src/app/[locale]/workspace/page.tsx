import Link from "next/link";
import { notFound } from "next/navigation";
import { Arrow, RadarMark } from "@/components/brand";
import { isLocale, messages } from "@/lib/i18n";
import type { components } from "@contracts";
import { evidenceCopy, evidenceTitle } from "@/lib/evidence-copy";
import { readEvidence } from "@/lib/evidence-server";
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
  const data = await readEvidence<components["schemas"]["EvidencePage"]>("evidence?order=observed");
  const evidence = evidenceCopy(locale);
  const latest = data?.items.slice(0, 3) ?? [];
  return (
    <>
      <div className="workspace-intro">
        <p className="eyebrow">{copy.overview}</p>
        <h1>{copy.workspaceHello.replace("{name}", () => account.name)}</h1>
        <p>{copy.workspaceIntro}</p>
      </div>
      {latest.length > 0 ? <section className="evidence-section">
        <h2>{evidence.evidence}</h2>
        <ul className="evidence-history">{latest.map((record) => <li key={record.id}>
          <Link className="text-action" href={`/${locale}/workspace/evidence/${record.id}`}>{evidenceTitle(record, locale) ?? evidence.noTitle}</Link>
          <p>{record.origin_label}</p>
        </li>)}</ul>
        <Link className="text-action" href={`/${locale}/workspace/evidence`}>{evidence.evidence}<Arrow /></Link>
      </section> : <section className="empty-radar" aria-labelledby="empty-title">
        <RadarMark className="empty-mark" />
        <div>
          <h2 id="empty-title">{copy.emptyTitle}</h2>
          <p>{copy.emptyText}</p>
          <Link className="text-action" href={`/${locale}/workspace/settings`}>{copy.settings}<Arrow /></Link>
        </div>
      </section>}
    </>
  );
}
