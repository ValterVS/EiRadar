import Link from "next/link";
import { redirect } from "next/navigation";
import { AuthForm } from "./auth-form";
import { RadarMark } from "./brand";
import { messages, type Locale } from "@/lib/i18n";
import { getAccount } from "@/lib/session";

export async function AuthPage({ locale, register }: { locale: Locale; register: boolean }) {
  const account = await getAccount();
  if (account) redirect(`/${account.locale}/workspace`);
  const copy = messages[locale];
  return (
    <main className="frame auth-page" id="conteudo" tabIndex={-1}>
      <div className="auth-editorial">
        <p className="eyebrow">{copy.category}</p>
        <p className="auth-statement">{copy.headline[0]} {copy.headline[1]} <em>{copy.headline[2]}</em></p>
        <RadarMark className="auth-emblem" />
      </div>
      <section className="auth-panel" aria-labelledby="auth-title">
        <h1 id="auth-title">{register ? copy.signUpTitle : copy.signInTitle}</h1>
        <p className="subtle">{register ? copy.signUpNote : copy.signInNote}</p>
        <AuthForm locale={locale} register={register} />
        <p className="auth-alternative">
          {register ? copy.haveAccount : copy.newHere}{" "}
          <Link href={`/${locale}/${register ? "login" : "register"}`}>
            {register ? copy.login : copy.register}
          </Link>
        </p>
      </section>
    </main>
  );
}
