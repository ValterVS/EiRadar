"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { evidenceCopy } from "@/lib/evidence-copy";
import { evidenceMutation } from "@/lib/evidence-client";
import type { Locale } from "@/lib/i18n";

export function DeleteEvidence({ locale, id }: { locale: Locale; id: string }) {
  const copy = evidenceCopy(locale);
  const router = useRouter();
  const [confirm, setConfirm] = useState(false);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string>();
  async function remove() {
    setPending(true);
    const result = await evidenceMutation(`evidence/${id}`, {}, locale, "DELETE");
    if (result.error) {
      setError(result.error);
      setPending(false);
    } else {
      router.replace(`/${locale}/workspace/evidence`);
      router.refresh();
    }
  }
  return <div className="evidence-actions">
    {!confirm ? <button className="button button-quiet" type="button" onClick={() => setConfirm(true)}>{copy.remove}</button>
      : <div>
        <p>{copy.removePrompt}</p>
        <button className="button button-quiet" type="button" onClick={remove} disabled={pending}>{copy.removeConfirm}</button>{" "}
        <button className="button button-quiet" type="button" onClick={() => setConfirm(false)} disabled={pending}>{copy.removeBack}</button>
      </div>}
    {error && <p role="alert" className="form-error">{error}</p>}
  </div>;
}

export function CancelImport({ locale, id }: { locale: Locale; id: string }) {
  const copy = evidenceCopy(locale);
  const router = useRouter();
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string>();
  return <>
    <button className="button button-quiet" type="button" disabled={pending} onClick={async () => {
      setPending(true);
      const result = await evidenceMutation(`imports/${id}/cancel`, {}, locale);
      setError(result.error);
      setPending(false);
      router.refresh();
    }}>{pending ? copy.pending : copy.cancel}</button>
    {error && <p role="alert" className="form-error">{error}</p>}
  </>;
}

export function RefreshImports({ locale }: { locale: Locale }) {
  const router = useRouter();
  return <button className="button button-quiet" type="button" onClick={() => router.refresh()}>
    {evidenceCopy(locale).refresh}
  </button>;
}
