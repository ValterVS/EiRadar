import Link from "next/link";
import { notFound } from "next/navigation";
import { Arrow } from "@/components/brand";
import { EvidenceFigure } from "@/components/evidence-figure";
import { isLocale, messages } from "@/lib/i18n";

export default async function Home({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  if (!isLocale(locale)) notFound();
  const copy = messages[locale];
  return (
    <main id="conteudo" tabIndex={-1}>
      <section className="frame hero" aria-labelledby="hero-title">
        <div className="hero-copy">
          <p className="eyebrow">{copy.category}</p>
          <h1 id="hero-title">
            <span>{copy.headline[0]}</span>{" "}
            <span>{copy.headline[1]}</span>{" "}
            <em>{copy.headline[2]}</em>
          </h1>
          <p className="hero-intro">{copy.introduction}</p>
          <div className="hero-actions">
            <Link className="button" href={`/${locale}/register`}>{copy.register}<Arrow diagonal /></Link>
            <Link className="text-action" href="#metodo">{copy.methodLink}<Arrow /></Link>
          </div>
        </div>
        <EvidenceFigure locale={locale} />
      </section>
      <section id="metodo" className="method frame" aria-labelledby="method-title">
        <div className="section-intro">
          <h2 id="method-title">{copy.methodTitle}</h2>
          <p>{copy.methodNote}</p>
        </div>
        <ol className="method-steps">
          {copy.stages.map(([title, detail], index) => (
            <li key={title}>
              <div className="step-title"><span aria-hidden="true">0{index + 1}</span><h3>{title}</h3></div>
              <p>{detail}</p>
            </li>
          ))}
        </ol>
      </section>
      <section id="criterios" className="frame principles" aria-labelledby="principles-title">
        <h2 id="principles-title">{copy.principlesTitle}</h2>
        <p>{copy.principlesCopy}</p>
      </section>
    </main>
  );
}
