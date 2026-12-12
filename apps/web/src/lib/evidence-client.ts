import { evidenceCopy, label } from "./evidence-copy";
import type { Locale } from "./i18n";

export async function evidenceMutation<T>(
  path: string, body: object, locale: Locale, method: "POST" | "DELETE" = "POST",
): Promise<{ value?: T; error?: string }> {
  const copy = evidenceCopy(locale);
  try {
    const response = await fetch(`/api/${path}`, {
      method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
    });
    if (!response.ok) {
      const { code } = await response.json() as { code: string };
      const errors = {
        invalid_import: copy.invalid_import, invalid_input: copy.invalid_input,
        evidence_capacity: copy.evidence_capacity, evidence_not_found: copy.evidence_not_found,
        import_not_found: copy.import_not_found,
      };
      return { error: label(errors, code, copy.failure) };
    }
    if (response.status === 204) return {};
    return { value: await response.json() };
  } catch {
    return { error: copy.failure };
  }
}
