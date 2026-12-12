import { notFound } from "next/navigation";
import type { components } from "@contracts";
import { readEvidence } from "@/lib/evidence-server";
import { evidenceCopy, label } from "@/lib/evidence-copy";
import { accountDate, isLocale } from "@/lib/i18n";
import { requireAccount } from "@/lib/session";

export default async function Sources({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  if (!isLocale(locale)) notFound();
  await requireAccount(locale);
  const copy = evidenceCopy(locale);
  const sources = await readEvidence<components["schemas"]["SourceSummary"][]>("sources");
  return <>
    <div className="workspace-intro"><h1>{copy.sources}</h1><p>{copy.sourceIntro}</p></div>
    <div className="source-list">
      {sources?.map((source) => <article key={source.id} className="source-row">
        <div><h2><a href={source.official_url} rel="noreferrer">{source.name}</a></h2>
          <p>{source.publisher} · {source.country}</p>
          <p>{label(copy.sourceLimits, source.id, copy.unavailable)}</p>
          <a className="text-action" href={source.documentation_url} rel="noreferrer">{copy.documentation}</a>
        </div>
        <dl className="evidence-meta">
          <div><dt>{copy.governance}</dt><dd>{label(copy.states, source.governance, copy.unavailable)}</dd></div>
          <div><dt>{copy.qualification}</dt><dd>{label(copy.states, source.qualification, copy.unavailable)}</dd></div>
          <div><dt>{copy.operation}</dt><dd>{label(copy.states, source.operation, copy.unavailable)}</dd></div>
          <div><dt>{copy.policy}</dt><dd>{source.terms_url ? <a href={source.terms_url} rel="noreferrer">{source.license ?? copy.pendingPolicy}</a> : copy.pendingPolicy}</dd></div>
          <div><dt>{copy.lastRun}</dt><dd>{source.last_collection
            ? `${accountDate(source.last_collection.start, locale)} – ${accountDate(source.last_collection.end, locale)} · ${label(copy.states, source.last_collection.result.state, copy.unavailable)}`
            : copy.noRun}</dd></div>
          {source.last_collection && <>
            <div><dt>{copy.requests}</dt><dd>{source.last_collection.requests}</dd></div>
            <div><dt>{copy.pages}</dt><dd>{source.last_collection.pages} · {source.last_collection.result.complete ? copy.coverageComplete : copy.coveragePartial}</dd></div>
            <div><dt>{copy.received}</dt><dd>{source.last_collection.result.received}</dd></div>
            <div><dt>{copy.accepted}</dt><dd>{source.last_collection.result.accepted}</dd></div>
            <div><dt>{copy.rejected}</dt><dd>{source.last_collection.result.rejected}</dd></div>
            <div><dt>{copy.duplicates}</dt><dd>{source.last_collection.result.duplicates}</dd></div>
          </>}
        </dl>
      </article>)}
    </div>
  </>;
}
