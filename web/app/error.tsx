"use client";

import { ErrorState } from "@/components/States";
import { t } from "@/lib/i18n/id";

export default function RouteError({ reset }: { error: Error; reset: () => void }) {
  return (
    <div className="mx-auto max-w-xl px-4 py-16 sm:px-6">
      <h1 className="mb-6 text-[2rem] leading-tight font-extrabold tracking-tight">{t.states.errorTitle}</h1>
      <ErrorState onRetry={reset} />
    </div>
  );
}
