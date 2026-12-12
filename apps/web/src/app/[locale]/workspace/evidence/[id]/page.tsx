import Link from "next/link";
import { notFound } from "next/navigation";
import type { components } from "@contracts";
import { DeleteEvidence } from "@/components/evidence-actions";
import { evidenceCopy, evidenceTitle, label } from "@/lib/evidence-copy";
import { readEvidence } from "@/lib/evidence-server";
import { accountDate, isLocale } from "@/lib/i18n";
import { requireAccount } from "@/lib/session";

type Props = { params: Promise<{ locale: string; id: string }>; searchParams: Promise<{ history?: string }> };

export default async function EvidenceDetail({ params, searchParams }: Props) {
  const { locale, id } = await params;
  if (!isLocale(locale) || !/^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/.test(id)) notFound();
  await requireAccount(locale);
  const requested = Number((await searchParams).history ?? 1);
  const page = Number.isInteger(requested) && requested >= 1 && requested <= 500 ? requested : 1;
  const record = await readEvidence<components["schemas"]["EvidenceDetail"]>(`evidence/${id}?history=${page}`);
  if (!record) notFound();

  const copy = evidenceCopy(locale);
  const base = `/${locale}/workspace/evidence`;
  const date = (value: string | null | undefined) => value ? accountDate(value, locale) : copy.unavailable;
  const fields: [string, string | null | undefined][] = [
    [copy.originalId, record.original_id], [copy.published, date(record.published_on)],
    [copy.event, date(record.event_on)], [copy.observedOn, date(record.last_observed)],
    [copy.language, record.language], [copy.country, record.country], [copy.region, record.region],
    [copy.kind, label(copy.kinds, record.kind, copy.unavailable)], [copy.category, record.category],
    [copy.procurement_type, record.procurement_type], [copy.procurement_status, record.procurement_status],
    [copy.buyer_id, record.buyer_id],
  ];
  if (record.authorization) fields.push([copy.rights, record.authorization]);
  if (record.attribution) fields.push([copy.attribution, record.attribution]);
  const keys = { title: copy.title, description: copy.description, url: copy.reference,
    published_on: copy.published, country: copy.country, language: copy.language, amounts: copy.amount };
  return <>
    <div className="workspace-intro">
      <Link className="text-action" href={base}>← {copy.evidence}</Link>
      <h1>{evidenceTitle(record, locale) ?? copy.noTitle}</h1>
      <p>{record.origin_label}{record.private ? ` · ${copy.private}` : ""}</p>
    </div>
    {record.description && <p className="evidence-description">{record.description}</p>}
    <section className="evidence-section" aria-labelledby="origin-heading">
      <h2 id="origin-heading">{copy.provenance}</h2>
      {record.url && <a className="text-action" href={record.url} rel="noreferrer">{copy.reference} ↗</a>}
      <dl className="evidence-meta detail-meta">
        {fields.map(([name, value]) => <div key={name}><dt>{name}</dt><dd>{value ?? copy.unavailable}</dd></div>)}
      </dl>
    </section>
    {record.localized_titles && <section className="evidence-section">
      <h2>{copy.availableTitles}</h2>
      <dl className="evidence-meta">
        {Object.entries(record.localized_titles).map(([language, title]) =>
          <div key={language}><dt>{language}</dt><dd lang={language}>{title}</dd></div>)}
      </dl>
    </section>}
    {record.amounts.length > 0 && <section className="evidence-section">
      <h2>{copy.amount}</h2><p>{copy.originalCurrency}</p>
      <ul className="evidence-amounts">{record.amounts.map((amount, index) => <li key={index}>
        {copy.amounts[amount.meaning]} · <strong>{new Intl.NumberFormat(locale, {
          style: "currency", currency: amount.currency, maximumFractionDigits: 6,
        }).format(amount.amount as `${number}`)}</strong>
        {amount.reference_on && ` · ${copy.referenceOn} ${date(amount.reference_on)}`}
        {amount.contract_id && ` · ${copy.contract} ${amount.contract_id}`}
      </li>)}</ul>
    </section>}
    <section className="evidence-section">
      <h2>{copy.limitations}</h2><p>{record.missing.length ? record.missing.map((key) => label(keys, key, copy.unavailable)).join(" · ") : copy.noMissing}</p>
    </section>
    {record.related.length > 0 && <section className="evidence-section">
      <h2>{copy.related}</h2><ul>{record.related.map((relation) => <li key={relation.id}>
        <Link className="text-action" href={`${base}/${relation.id}`}>{relation.title ?? copy.noTitle}</Link>
        {" · "}{copy[relation.relation]}
      </li>)}</ul>
    </section>}
    <section className="evidence-section">
      <h2>{copy.history}</h2>
      <ol className="evidence-history">{record.history.map((revision) => <li key={revision.number}>
        <strong>{copy.revision} {revision.number}</strong> · {date(revision.observed_at)}
        {evidenceTitle(revision, locale) && <p>{evidenceTitle(revision, locale)}</p>}
        {revision.description && revision.description !== record.description && <p>{revision.description}</p>}
      </li>)}</ol>
      <div className="evidence-pages">
        {page > 1 && <Link className="text-action" href={`${base}/${id}?history=${page - 1}`}>{copy.previous}</Link>}
        {record.has_more_history && <Link className="text-action" href={`${base}/${id}?history=${page + 1}`}>{copy.next}</Link>}
      </div>
    </section>
    {record.private && <DeleteEvidence locale={locale} id={id} />}
  </>;
}
