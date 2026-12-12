import Link from "next/link";
import { notFound } from "next/navigation";
import type { components } from "@contracts";
import { CancelImport, RefreshImports } from "@/components/evidence-actions";
import { CsvImport, ManualEvidence } from "@/components/evidence-imports";
import { evidenceCopy, label } from "@/lib/evidence-copy";
import { readEvidence } from "@/lib/evidence-server";
import { accountDate, isLocale } from "@/lib/i18n";
import { requireAccount } from "@/lib/session";

type Props = { params: Promise<{ locale: string }>; searchParams: Promise<{ page?: string }> };

export default async function Imports({ params, searchParams }: Props) {
  const { locale } = await params;
  if (!isLocale(locale)) notFound();
  await requireAccount(locale);
  const requested = Number((await searchParams).page ?? 1);
  const page = Number.isInteger(requested) && requested >= 1 && requested <= 500 ? requested : 1;
  const copy = evidenceCopy(locale);
  const jobs = await readEvidence<components["schemas"]["JobSummary"][]>(`imports?page=${page}`);
  return <>
    <div className="workspace-intro"><h1>{copy.imports}</h1><p>{copy.importsIntro}</p></div>
    <details className="import-section">
      <summary>{copy.manual}</summary><div className="import-body"><ManualEvidence locale={locale} /></div>
    </details>
    <details className="import-section">
      <summary>{copy.csv}</summary><div className="import-body"><CsvImport locale={locale} /></div>
    </details>
    <section id="historico" className="evidence-section" aria-labelledby="import-history">
      <div className="import-history-heading"><h2 id="import-history">{copy.processing}</h2><RefreshImports locale={locale} /></div>
      {jobs?.length === 0 && <p>{copy.noImports}</p>}
      <ul className="evidence-history">{jobs?.map((job) => <li key={job.id}>
        <strong>{label(copy.states, job.state, copy.unavailable)}</strong> · {accountDate(job.created_at, locale)}
        <p>{copy.received} {job.received} · {copy.accepted} {job.accepted} · {copy.revised} {job.revised} · {copy.duplicates} {job.duplicates} · {copy.rejected} {job.rejected}</p>
        {job.finished_at ? <p>{job.complete ? copy.complete : copy.partial}</p>
          : !job.cancel_requested && <CancelImport locale={locale} id={job.id} />}
      </li>)}</ul>
      <div className="evidence-pages">
        {page > 1 && <Link className="text-action" href={`?page=${page - 1}#historico`}>{copy.previous}</Link>}
        {jobs?.length === 20 && page < 500 && <Link className="text-action" href={`?page=${page + 1}#historico`}>{copy.next}</Link>}
      </div>
    </section>
  </>;
}
