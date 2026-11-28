import { t } from "@/lib/i18n/id";

/** A single drop — the Setetes mark. */
export function DropMark({ className = "h-7 w-7" }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" aria-hidden="true" className={className}>
      <path
        d="M16 2.5c-1.2 2.6-4.1 6.6-6.7 10.2C6.9 16 5.5 18.5 5.5 21a10.5 10.5 0 0 0 21 0c0-2.5-1.4-5-3.8-8.3C20.1 9.1 17.2 5.1 16 2.5Z"
        fill="var(--color-brand)"
      />
      <path
        d="M11.2 21.4a4.9 4.9 0 0 0 4.1 4.6"
        fill="none"
        stroke="#fff"
        strokeOpacity=".75"
        strokeWidth="2"
        strokeLinecap="round"
      />
    </svg>
  );
}

export function Wordmark() {
  return (
    <span className="flex items-center gap-2">
      <DropMark />
      <span className="text-xl font-extrabold tracking-tight text-ink">{t.nav.brand}</span>
    </span>
  );
}
