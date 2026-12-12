import { cache } from "react";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { readAccount } from "./backend";
import type { Locale } from "./i18n";

export const getAccount = cache(async () => {
  const store = await cookies();
  const token = store.get("__Host-eiradar_session") ?? store.get("eiradar_session");
  return readAccount(token ? `${token.name}=${encodeURIComponent(token.value)}` : "");
});

export async function requireAccount(locale: Locale) {
  const account = await getAccount();
  if (!account) redirect(`/${locale}/login`);
  if (account.locale !== locale) redirect(`/${account.locale}/workspace`);
  return account;
}
