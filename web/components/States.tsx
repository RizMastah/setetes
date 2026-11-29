"use client";

import { RotateCcw, TriangleAlert } from "lucide-react";
import { useRouter } from "next/navigation";
import { useTransition } from "react";

import { t } from "@/lib/i18n/id";

export function Skeleton({ className = "" }: { className?: string }) {
  return <div aria-hidden="true" className={`animate-pulse rounded-xl bg-sunk ${className}`} />;
}

/** Visible loading text above skeleton blocks, so a slow first request never looks like an empty page. */
export function LoadingNote({ text, slow = false }: { text: string; slow?: boolean }) {
  return (
    <p role="status" className="mb-3 flex flex-col gap-0.5">
      <span className="font-semibold text-ink">{text}</span>
      {slow && <span className="max-w-xl text-[0.95rem] text-muted">{t.common.loadingSlow}</span>}
    </p>
  );
}

export function ErrorState({ message, onRetry }: { message?: string; onRetry?: () => void }) {
  const router = useRouter();
  const [pending, start] = useTransition();
  const retry = onRetry ?? (() => start(() => router.refresh()));
  return (
    <div role="alert" className="rounded-[var(--radius-card)] border border-line-strong bg-surface p-5">
      <p className="flex items-start gap-2 font-semibold">
        <TriangleAlert className="mt-0.5 h-5 w-5 shrink-0 text-brand" aria-hidden="true" />
        {message ?? t.common.genericError}
      </p>
      <button
        type="button"
        onClick={retry}
        disabled={pending}
        className="mt-3 inline-flex min-h-11 items-center gap-2 rounded-full border border-line-strong px-4 font-semibold hover:bg-sunk disabled:opacity-60"
      >
        <RotateCcw className="h-4 w-4" aria-hidden="true" />
        {t.common.retry}
      </button>
    </div>
  );
}

export function EmptyState({ title, hint, children }: { title: string; hint?: string; children?: React.ReactNode }) {
  return (
    <div className="rounded-[var(--radius-card)] border border-dashed border-line-strong p-6">
      <p className="font-semibold">{title}</p>
      {hint && <p className="mt-1 text-muted">{hint}</p>}
      {children && <div className="mt-4">{children}</div>}
    </div>
  );
}
