import type { components } from "@contracts";
import { messages, type Locale, type Theme } from "./i18n";

export type Account = components["schemas"]["Account"];

export function rememberPreference(key: "locale" | "theme", value: Locale | Theme) {
  const secure = window.location.protocol === "https:" ? "; Secure" : "";
  document.cookie = `eiradar_${key}=${value}; Path=/; Max-Age=31536000; SameSite=Lax${secure}`;
  if (key === "theme") document.documentElement.dataset.theme = value;
}

export function applyPreferences(account: Pick<Account, "locale" | "theme">) {
  rememberPreference("locale", account.locale);
  rememberPreference("theme", account.theme);
}

const errorCodes = [
  "invalid_input", "invalid_credentials", "registration_unavailable", "session_required",
  "incorrect_password", "rate_limited", "unavailable",
] as const;

export async function accountRequest<Result>(
  path: string,
  method: "POST" | "PATCH",
  body: object,
  locale: Locale,
): Promise<{ data: Result; error?: never } | { data?: never; error: string }> {
  const copy = messages[locale];
  try {
    const response = await fetch(`/api/${path}`, {
      method,
      body: JSON.stringify(body),
      headers: { "Content-Type": "application/json" },
    });
    if (!response.ok) {
      const error = await response.json() as components["schemas"]["ErrorBody"];
      const code = errorCodes.find((value) => value === error.code);
      return { error: code ? copy[code] : copy.unavailable };
    }
    const data = response.status === 204 ? undefined : await response.json();
    return { data };
  } catch {
    return { error: copy.unavailable };
  }
}

export function navigateAfterAccountChange(path: string) {
  // Reload the document to discard prefetched content from the previous session or locale.
  window.location.assign(new URL(path, window.location.origin).href);
}
