import Link from "next/link";
import { notFound } from "next/navigation";
import type { components } from "@contracts";
import { readEvidence } from "@/lib/evidence-server";
import { evidenceCopy, evidenceTitle, label } from "@/lib/evidence-copy";
import { accountDate, isLocale } from "@/lib/i18n";
import { requireAccount } from "@/lib/session";

type Props = {
  params: Promise<{ locale: string }>;
  searchParams: Promise<Record<string, string | string[] | undefined>>;
};
type Schemas = components["schemas"];

export default async function EvidencePage({ params, searchParams }: Props) {
  const { locale } = await params;
  if (!isLocale(locale)) notFound();
  await requireAccount(locale);
  const filters = await searchParams;
  const copy = evidenceCopy(locale);
  const base = `/${locale}/workspace`;
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(filters)) {
    if (typeof value === "string" && value &&
        ["q", "source", "country", "kind", "start", "end", "order", "page"].includes(key)) {
      query.set(key, value);
    }
  }
  let result: Schemas["EvidencePage"] | null = null;
  let sources: Schemas["SourceSummary"][] | null = null;
  try {
    [result, sources] = await Promise.all([
      readEvidence<Schemas["EvidencePage"]>(`evidence?${query}`),
      readEvidence<Schemas["SourceSummary"][]>("sources"),
    ]);
  } catch {
    // Keep filters available when a URL contains invalid values.
  }
  function pageLink(page: number) {
    const next = new URLSearchParams(query);
    next.set("page", String(page));
    return `${base}/evidence?${next}`;
  }
  return <>
    <div className="workspace-intro">
      <h1>{copy.evidence}</h1><p>{copy.evidenceIntro}</p>
    </div>
    <form className="evidence-filters" action={`${base}/evidence`}>
      <label className="field wide">{copy.search}<input name="q" maxLength={160} defaultValue={query.get("q") ?? ""} /></label>
      <label className="field">{copy.source}<select name="source" defaultValue={query.get("source") ?? ""}>
        <option value="">{copy.all}</option><option value="private">{copy.private}</option>
        {sources?.map((source) => <option key={source.id} value={source.id}>{source.name}</option>)}
      </select></label>
      <label className="field">{copy.country}<input name="country" maxLength={2} pattern="[A-Z]{2}" placeholder="BR" defaultValue={query.get("country") ?? ""} /></label>
      <label className="field">{copy.kind}<select name="kind" defaultValue={query.get("kind") ?? ""}>
        <option value="">{copy.all}</option>
        {Object.entries(copy.kinds).map(([key, name]) => <option key={key} value={key}>{name}</option>)}
      </select></label>
      <label className="field">{copy.start}<input name="start" type="date" defaultValue={query.get("start") ?? ""} /></label>
      <label className="field">{copy.end}<input name="end" type="date" defaultValue={query.get("end") ?? ""} /></label>
      <label className="field">{copy.order}<select name="order" defaultValue={query.get("order") ?? "recent"}>
        <option value="recent">{copy.recent}</option><option value="oldest">{copy.oldest}</option><option value="observed">{copy.observed}</option>
      </select></label>
      <button className="button button-small" type="submit">{copy.apply}</button>
    </form>
    {!result && <p className="form-error" role="alert">{copy.failure}</p>}
    {result?.items.length === 0 && <section className="evidence-empty"><h2>{copy.empty}</h2>
      <p>{copy.emptyHint}</p><Link className="text-action" href={`${base}/imports`}>{copy.imports}</Link>
    </section>}
    {result && result.items.length > 0 && <ul className="evidence-list">
      {result.items.map((record) => <li key={record.id}>
        <div><Link href={`${base}/evidence/${record.id}`}>{evidenceTitle(record, locale) ?? copy.noTitle}</Link>
          {record.description && <p>{record.description}</p>}</div>
        <div><p>{record.origin_label}</p><p>{label(copy.kinds, record.kind, copy.unavailable)}</p></div>
        <div><p>{record.country ?? copy.unavailable}</p><p>{record.published_on ? accountDate(record.published_on, locale) : copy.unavailable}</p></div>
      </li>)}
    </ul>}
    {result && <div className="evidence-pages">
      {result.page > 1 && <Link className="text-action" href={pageLink(result.page - 1)}>{copy.previous}</Link>}
      {result.has_more && <Link className="text-action" href={pageLink(result.page + 1)}>{copy.next}</Link>}
    </div>}
  </>;
}
