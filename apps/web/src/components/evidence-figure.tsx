import { messages, type Locale } from "@/lib/i18n";

export function EvidenceFigure({ locale }: { locale: Locale }) {
  const copy = messages[locale];
  const [evidence, signal, hypothesis] = copy.graphicLabels;
  return (
    <figure className="evidence-figure" aria-labelledby="figure-title">
      <div className="figure-heading">
        <div className="figure-kicker"><span aria-hidden="true" />{copy.illustration}</div>
        <h2 id="figure-title">{copy.graphicTitle}</h2>
      </div>
      <svg className="figure-diagram" viewBox="0 0 450 312" aria-hidden="true">
        <g fill="none" stroke="var(--diagram-grid)" strokeWidth="1">
          <path d="M18 157h414M216 3v302" />
          <circle cx="216" cy="157" r="42" />
          <circle cx="216" cy="157" r="84" />
          <circle cx="216" cy="157" r="126" />
          <circle cx="216" cy="157" r="149" strokeDasharray="2 6" />
        </g>
        <path d="m216 157 88-120a149 149 0 0 1 56 78Z" fill="var(--diagram-sector)" />
        <path d="m110 232 106-75 88-120" fill="none" stroke="var(--diagram-accent)" strokeWidth="1.4" />
        <path d="M26 232h84m106-75h101m-13-120h62" fill="none" stroke="var(--diagram-guide)" strokeDasharray="3 4" />
        <g fill="var(--diagram-text)" fontSize="12" fontFamily="Geist Mono Variable, monospace">
          <text x="25" y="221">{evidence}</text>
          <text x="267" y="178">{signal}</text>
          <text x="320" y="24">{hypothesis}</text>
        </g>
        <g fill="var(--diagram-accent)" stroke="var(--diagram-panel)" strokeWidth="3">
          <circle cx="110" cy="232" r="5.5" />
          <circle cx="216" cy="157" r="7" />
          <circle cx="304" cy="37" r="5.5" />
        </g>
        <circle cx="216" cy="157" r="12" stroke="var(--diagram-accent)" fill="none" />
        <path d="M21 15h16m-16 0v16m391 247h16m0-16v16" fill="none" stroke="var(--diagram-guide)" />
      </svg>
      <figcaption>{copy.graphicCaption}</figcaption>
    </figure>
  );
}
