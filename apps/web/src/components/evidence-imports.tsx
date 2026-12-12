"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import type { components } from "@contracts";
import { evidenceCopy, label } from "@/lib/evidence-copy";
import { evidenceMutation } from "@/lib/evidence-client";
import type { Locale } from "@/lib/i18n";
import { FormMessage } from "./form-parts";

type Schemas = components["schemas"];

export function ManualEvidence({ locale }: { locale: Locale }) {
  const copy = evidenceCopy(locale);
  const router = useRouter();
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string>();
  const [success, setSuccess] = useState<string>();
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPending(true);
    setSuccess(undefined);
    setError(undefined);
    const element = event.currentTarget;
    const data = new FormData(element);
    const fields = Object.fromEntries(Array.from(data.entries()).filter(([, value]) => String(value).trim()));
    const { amount, currency, meaning, rights_confirmed, ...record } = fields;
    if (!rights_confirmed || ((amount || currency) && !(amount && currency))) {
      setError(copy.invalid_input);
      setPending(false);
      return;
    }
    const amounts = amount ? [{ amount, currency, meaning }] : [];
    const result = await evidenceMutation<Schemas["EvidenceItem"]>("evidence", { ...record, rights_confirmed: true, amounts }, locale);
    setPending(false);
    if (result.error) setError(result.error);
    else {
      element.reset();
      setSuccess(copy.entered);
      router.refresh();
    }
  }
  return <form className="form-stack" onSubmit={submit}>
    <div className="import-fields">
      <label className="field">{copy.originalId}<input name="original_id" maxLength={255} required /></label>
      <label className="field">{copy.originLabel}<input name="origin_label" maxLength={160} required /></label>
      <label className="field wide">{copy.title}<input name="title" maxLength={300} required /></label>
      <label className="field wide">{copy.description}<textarea name="description" maxLength={8000} rows={4} /></label>
      <label className="field wide">{copy.reference}<input name="url" type="url" maxLength={1000} /></label>
      <label className="field">{copy.kind}<select name="kind" defaultValue="unknown">
        {Object.entries(copy.kinds).filter(([key]) => key !== "ai_generated").map(([key, name]) =>
          <option value={key} key={key}>{name}</option>)}
      </select></label>
      <label className="field">{copy.published}<input name="published_on" type="date" /></label>
      <label className="field">{copy.event}<input name="event_on" type="date" /></label>
      <label className="field">{copy.language}<input name="language" maxLength={12} placeholder="pt-BR" /></label>
      <label className="field">{copy.country}<input name="country" maxLength={2} pattern="[A-Z]{2}" placeholder="BR" /></label>
      <label className="field">{copy.region}<input name="region" maxLength={120} /></label>
      <label className="field wide">{copy.category}<input name="category" maxLength={120} /></label>
    </div>
    <fieldset className="import-money">
      <legend>{copy.amount}</legend>
      <div className="import-fields money-fields">
        <label className="field">{copy.meaning}<select name="meaning">
          {Object.entries(copy.amounts).map(([key, name]) => <option key={key} value={key}>{name}</option>)}
        </select></label>
        <label className="field">{copy.value}<input name="amount" type="number" min="0" step="any" /></label>
        <label className="field">{copy.currency}<input name="currency" pattern="[A-Z]{3}" maxLength={3} placeholder="BRL" /></label>
      </div>
    </fieldset>
    <label className="field">{copy.rights}<textarea name="authorization" required minLength={8} maxLength={500} rows={2} />
      <span className="field-hint">{copy.rightsHint}</span></label>
    <label className="check-label"><input type="checkbox" name="rights_confirmed" required />{copy.rightsConfirm}</label>
    <FormMessage error={error} success={success} />
    <div><button className="button button-small" type="submit" disabled={pending}>{pending ? copy.pending : copy.save}</button></div>
  </form>;
}

export function CsvImport({ locale }: { locale: Locale }) {
  const copy = evidenceCopy(locale);
  const router = useRouter();
  const [raw, setRaw] = useState("");
  const [fileName, setFileName] = useState("");
  const [preview, setPreview] = useState<{ input: Schemas["CsvInput"]; result: Schemas["CsvPreview"]; key: string }>();
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string>();
  const [success, setSuccess] = useState<string>();
  const [partial, setPartial] = useState(false);

  async function validate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    setPending(true);
    setError(undefined);
    setPreview(undefined);
    setPartial(false);
    setSuccess(undefined);
    const input: Schemas["CsvInput"] = {
      csv: raw, authorization: String(data.get("authorization")), rights_confirmed: true,
    };
    const response = await evidenceMutation<Schemas["CsvPreview"]>("imports/preview", input, locale);
    setPending(false);
    if (response.value) setPreview({ input, result: response.value, key: crypto.randomUUID() });
    else setError(response.error);
  }

  async function confirm() {
    if (!preview) return;
    setPending(true);
    setError(undefined);
    const payload: Schemas["ConfirmCsv"] = {
      ...preview.input, idempotency_key: preview.key, allow_partial: partial,
    };
    const response = await evidenceMutation<Schemas["JobSummary"]>("imports", payload, locale);
    setPending(false);
    if (response.error) setError(response.error);
    else {
      setPreview(undefined);
      setRaw("");
      setFileName("");
      setSuccess(copy.recorded);
      router.refresh();
    }
  }

  return <div className="form-stack">
    <form className="form-stack" onSubmit={validate} onChange={() => setPreview(undefined)}>
      <div className="field csv-file">
        <input className="sr-only" id="evidence-csv-file" type="file" accept=".csv,text/csv"
          aria-describedby="evidence-csv-file-note" onChange={async (event) => {
        const file = event.target.files?.[0];
        event.target.value = "";
        if (!file) return;
        if (file.size > 65536) {
          setRaw("");
          setFileName("");
          setError(copy.errors.too_large);
          return;
        }
        try {
          setRaw(new TextDecoder("utf-8", { fatal: true }).decode(await file.arrayBuffer()));
          setFileName(file.name);
          setError(undefined);
        } catch {
          setRaw("");
          setFileName("");
          setError(copy.errors.invalid_csv);
        }
        }} />
        <div className="csv-file-row">
          <label className="button button-quiet" htmlFor="evidence-csv-file">{copy.upload}</label>
          <span>{fileName || copy.noFile}</span>
        </div>
        <span id="evidence-csv-file-note" className="field-hint">{copy.csvHint}</span>
      </div>
      <details><summary>{copy.fields}</summary><code className="csv-header">original_id,origin_label,title,description,url,kind,language,country,region,published_on,event_on,category,amount,currency,meaning,reference_on,contract_id</code></details>
      <label className="field">{copy.csvText}<textarea value={raw} onChange={(event) => setRaw(event.target.value)} maxLength={65536} rows={5} required /></label>
      <label className="field">{copy.rights}<textarea name="authorization" required minLength={8} maxLength={500} rows={2} />
        <span className="field-hint">{copy.rightsHint}</span></label>
      <label className="check-label"><input type="checkbox" required />{copy.rightsConfirm}</label>
      <div><button className="button button-small" type="submit" disabled={pending}>{pending ? copy.pending : copy.preview}</button></div>
    </form>
    {preview && <section className="import-preview" aria-live="polite">
      <strong>{copy.accepted} {preview.result.accepted} · {copy.rejected} {preview.result.errors.length}</strong>
      {preview.result.sample.length > 0 && <ul>{preview.result.sample.map((text, index) => <li key={index}>{text ?? copy.noTitle}</li>)}</ul>}
      {preview.result.errors.length > 0 && <>
        <ul>{preview.result.errors.map((issue, index) => <li key={index}>
          {copy.row} {issue.line} · {issue.field} · {label(copy.errors, issue.code, copy.failure)}
        </li>)}</ul>
        {preview.result.accepted > 0 && <label className="check-label">
          <input type="checkbox" checked={partial} onChange={(event) => setPartial(event.target.checked)} />{copy.allowPartial}
        </label>}
      </>}
      {preview.result.accepted > 0 && <button className="button button-small" type="button" onClick={confirm}
        disabled={pending || (preview.result.errors.length > 0 && !partial)}>
        {pending ? copy.pending : copy.confirm}
      </button>}
    </section>}
    <FormMessage error={error} success={success} />
  </div>;
}
