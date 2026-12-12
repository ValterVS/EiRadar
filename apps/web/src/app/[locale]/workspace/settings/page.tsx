import { notFound } from "next/navigation";
import { SettingsForm } from "@/components/settings-forms";
import { accountDate, isLocale, messages } from "@/lib/i18n";
import { requireAccount } from "@/lib/session";

type Props = { params: Promise<{ locale: string }> };

export async function generateMetadata({ params }: Props) {
  const { locale } = await params;
  return isLocale(locale) ? { title: messages[locale].settings } : {};
}

export default async function Settings({ params }: Props) {
  const { locale } = await params;
  if (!isLocale(locale)) notFound();
  const account = await requireAccount(locale);
  const copy = messages[locale];
  return (
    <>
      <div className="workspace-intro settings-intro">
        <h1>{copy.settings}</h1>
        <p>{copy.memberSince} <time dateTime={account.created_at}>{accountDate(account.created_at, locale)}</time></p>
      </div>
      <div className="settings-sections">
        {([
          ["profile", copy.profile, copy.profileNote],
          ["preferences", copy.preferences, copy.preferencesNote],
          ["password", copy.security, copy.securityNote],
        ] as const).map(([section, title, note]) => (
          <section className="settings-row" key={section} aria-labelledby={`${section}-title`}>
            <div>
              <h2 id={`${section}-title`}>{title}</h2>
              <p>{note}</p>
            </div>
            <SettingsForm account={account} section={section} />
          </section>
        ))}
      </div>
    </>
  );
}
