"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import type { components } from "@contracts";
import { accountRequest, navigateAfterAccountChange, applyPreferences, type Account } from "@/lib/browser";
import { validName, validPassword } from "@/lib/forms";
import { isLocale, isTheme, messages, type Locale } from "@/lib/i18n";
import { Field, FormMessage } from "./form-parts";

type Section = "profile" | "preferences" | "password";

export function SettingsForm({ account, section }: { account: Account; section: Section }) {
  const locale = account.locale;
  const copy = messages[locale];
  const router = useRouter();
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string>();
  const [success, setSuccess] = useState<string>();
  const [themes, setThemes] = useState(account.theme);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const element = event.currentTarget;
    const form = new FormData(element);
    setSuccess(undefined);
    setError(undefined);
    let body: components["schemas"]["Profile" | "Preferences" | "PasswordChange"];
    let target: Locale = locale;

    if (section === "profile") {
      const name = String(form.get("profile-name")).trim();
      if (!validName(name)) {
        setError(copy.invalid_input);
        element.querySelector<HTMLElement>("#profile-name")?.focus();
        return;
      }
      body = { name };
    } else if (section === "preferences") {
      const language = form.get("locale");
      const theme = form.get("theme");
      if (typeof language !== "string" || typeof theme !== "string" ||
        !isLocale(language) || !isTheme(theme)) {
        setError(copy.invalid_input);
        return;
      }
      target = language;
      body = { locale: language, theme };
    } else {
      const current_password = String(form.get("current-password"));
      const new_password = String(form.get("new-password"));
      const invalid = !validPassword(current_password, 1) ? "#current-password"
        : !validPassword(new_password) ? "#new-password" : undefined;
      if (invalid) {
        setError(copy.invalid_input);
        element.querySelector<HTMLElement>(invalid)?.focus();
        return;
      }
      body = { current_password, new_password };
    }

    setPending(true);
    const result = await accountRequest<Account | undefined>(
      `account/${section}`, section === "password" ? "POST" : "PATCH", body, locale,
    );
    setPending(false);
    if (result.error) {
      setError(result.error);
      return;
    }
    if (section === "preferences" && result.data) {
      applyPreferences(result.data);
      if (target !== locale) {
        navigateAfterAccountChange(`/${target}/workspace/settings`);
        return;
      }
    }
    if (section === "password") element.reset();
    setSuccess(section === "password" ? copy.passwordChanged : copy.saved);
    router.refresh();
  }

  return (
    <form className="form-stack settings-form" noValidate onSubmit={submit} aria-busy={pending}>
      {section === "profile" && <>
        <Field id="profile-name" label={copy.name} defaultValue={account.name} required maxLength={100} autoComplete="name" />
        <Field id="profile-email" label={copy.email} value={account.email} type="email" readOnly />
      </>}
      {section === "preferences" && <>
        <div className="field">
          <label htmlFor="locale">{copy.language}</label>
          <select id="locale" name="locale" defaultValue={account.locale}>
            <option value="pt-BR" lang="pt-BR">Português (Brasil)</option>
            <option value="en" lang="en">English</option>
          </select>
        </div>
        <fieldset className="theme-fieldset">
          <legend>{copy.theme}</legend>
          <div className="theme-options">
            {(["system", "light", "dark"] as const).map((theme) => (
              <label key={theme} className="theme-option">
                <input type="radio" name="theme" value={theme} checked={themes === theme}
                  onChange={() => setThemes(theme)} />
                {copy[theme]}
              </label>
            ))}
          </div>
        </fieldset>
      </>}
      {section === "password" && <>
        <Field id="current-password" label={copy.currentPassword} type="password" required maxLength={128} autoComplete="current-password" />
        <Field id="new-password" label={copy.newPassword} type="password" required maxLength={128}
          autoComplete="new-password" hint={copy.passwordHint} />
      </>}
      <FormMessage error={error} success={success} />
      <button className="button button-small" type="submit" disabled={pending}>
        {pending ? copy.pending : section === "password" ? copy.changePassword : copy.save}
      </button>
    </form>
  );
}
