import { ChevronRight } from "lucide-react";
import Link from "next/link";

import type { EventSummary } from "@/lib/api/types";
import { formatDayDate, formatShortDate, formatTimeRange } from "@/lib/format";
import { t } from "@/lib/i18n/id";

/** A small calendar leaf: weekday, day and month. Fixed size, never stretched. */
export function DateBlock({ date }: { date: string }) {
  const d = formatShortDate(date);
  return (
    <div className="flex h-[4.75rem] w-16 shrink-0 flex-col items-center justify-center self-start rounded-xl border border-line-strong bg-surface leading-none">
      <span className="sr-only">{formatDayDate(date)}</span>
      <span aria-hidden="true" className="text-sm font-bold text-brand">
        {d.weekday}
      </span>
      <span aria-hidden="true" className="tabular mt-1 text-[1.5rem] font-extrabold text-ink">
        {d.day}
      </span>
      <span aria-hidden="true" className="mt-1 text-sm font-semibold text-muted">
        {d.month}
      </span>
    </div>
  );
}

function Seats({ remaining }: { remaining: number }) {
  const tone = remaining === 0 ? "text-muted" : remaining <= 5 ? "text-low font-bold" : "text-safe";
  return <span className={`tabular font-semibold ${tone}`}>{t.events.remaining(remaining)}</span>;
}

/** One event in a list, linking to its detail page. */
export function EventRow({ event }: { event: EventSummary }) {
  const area = [event.area.kecamatan, event.area.city].filter(Boolean).join(", ");
  return (
    <li>
      <Link href={`/acara/${event.id}`} className="group flex items-center gap-4 py-4 hover:bg-surface/70 sm:px-2">
        <DateBlock date={event.date} />
        <div className="min-w-0 flex-1">
          <h3 className="text-[1.08rem] leading-snug font-bold text-ink group-hover:text-brand">{event.title}</h3>
          <p className="mt-1 text-muted">
            <span className="tabular">
              {formatTimeRange(event.start_time, event.end_time)} {t.common.wib}
            </span>
            <span aria-hidden="true">, </span>
            {event.location_name}
          </p>
          <p className="text-[0.95rem] text-muted">{area}</p>
          <p className="mt-1.5 text-[0.95rem]">
            <Seats remaining={event.remaining_slots} />
          </p>
        </div>
        <ChevronRight className="h-5 w-5 shrink-0 text-line-strong group-hover:text-brand" aria-hidden="true" />
      </Link>
    </li>
  );
}

/** Rows separated by hairlines instead of boxed cards. */
export function EventList({ children }: { children: React.ReactNode }) {
  return <ul className="divide-y divide-line border-y border-line">{children}</ul>;
}
