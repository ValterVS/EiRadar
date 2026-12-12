"use client";

import { useState, type FormEvent } from "react";
import type { components } from "@contracts";
import { accountRequest, navigateAfterAccountChange, applyPreferences, type Account } from "@/lib/browser";
import { validEmail, validName, validPassword } from "@/lib/forms";
import { isTheme, messages, type Locale } from "@/lib/i18n";
import { Arrow } from "./brand";
import { Field, FormMessage } from "./form-parts";

export function AuthForm({ locale, register }: { locale: Locale; register: boolean }) {
  const copy = messages[locale];
  const [error, setError] = useState<string>();
  const [invalidField, setInvalidField] = useState<string>();
  const [pending, setPending] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const formElement = event.currentTarget;
    const form = new FormData(formElement);
    const email = String(form.get("email")).trim();
    const name = String(form.get("name") ?? "").trim();
    const password = String(form.get("password"));
    const invalid = register && !validName(name) ? "name"
      : !validEmail(email) ? "email"
      : !validPassword(password, register ? 12 : 1) ? "password" : undefined;
    setInvalidField(invalid);
    if (invalid) {
      setError(copy.invalid_input);
      formElement.querySelector<HTMLElement>(`#${invalid}`)?.focus();
      return;
    }
    setError(undefined);
    setPending(true);
    const theme = document.documentElement.dataset.theme;
    const data: components["schemas"]["Registration"] | components["schemas"]["Login"] = register
      ? { email, name, password, locale, theme: isTheme(theme) ? theme : "system" }
      : { email, password };
    const result = await accountRequest<Account>(`auth/${register ? "register" : "login"}`, "POST", data, locale);
    if (result.data) {
      applyPreferences(result.data);
      navigateAfterAccountChange(`/${result.data.locale}/workspace`);
    } else {
      setError(result.error);
      setPending(false);
    }
  }

  return (
    <form className="form-stack" noValidate onSubmit={submit} aria-busy={pending}>
      {register && <Field id="name" label={copy.name} autoComplete="name" required maxLength={100}
        aria-invalid={invalidField === "name"} />}
      <Field id="email" label={copy.email} type="email" autoComplete="email" required maxLength={254}
        aria-invalid={invalidField === "email"} />
      <Field id="password" label={copy.password} type="password" required maxLength={128}
        aria-invalid={invalidField === "password"}
        hint={register ? copy.passwordHint : undefined}
        autoComplete={register ? "new-password" : "current-password"} />
      <FormMessage error={error} />
      <button className="button form-submit" type="submit" disabled={pending}>
        {pending ? copy.pending : register ? copy.register : copy.login}<Arrow />
      </button>
    </form>
  );
}
