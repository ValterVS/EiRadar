import Link from "next/link";
import type { Locale } from "@/lib/i18n";

export function RadarMark({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 40 40" fill="none" aria-hidden="true">
      <path d="M31 19.5A11.5 11.5 0 1 1 20.5 9M26 20a6 6 0 1 1-6-6M20 20 31 9"
        stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
      <circle cx="31" cy="9" r="2" fill="currentColor" />
    </svg>
  );
}

export function Brand({ locale }: { locale: Locale }) {
  return (
    <Link className="brand" href={`/${locale}`}>
      <RadarMark className="brand-mark" />
      <span>Ei<span>Radar</span></span>
    </Link>
  );
}

export function Arrow({ diagonal = false }: { diagonal?: boolean }) {
  return (
    <svg className="arrow" width="20" height="20" viewBox="0 0 20 20" fill="none" aria-hidden="true">
      <path d={diagonal ? "M5 15 15 5M6 5h9v9" : "M3 10h13m-5-5 5 5-5 5"}
        stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}
