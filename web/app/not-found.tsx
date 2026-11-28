import Link from "next/link";

import { t } from "@/lib/i18n/id";

export default function NotFound() {
  return (
    <div className="mx-auto max-w-xl px-4 py-16 sm:px-6">
      <h1 className="text-[2rem] leading-tight font-extrabold tracking-tight">{t.states.notFoundTitle}</h1>
      <p className="mt-2 text-muted">{t.states.notFoundBody}</p>
      <Link href="/" className="mt-6 inline-flex min-h-12 items-center rounded-full bg-ink px-6 font-bold text-paper">
        {t.states.backHome}
      </Link>
    </div>
  );
}
