import { Clock, MapPin } from "lucide-react";
import Link from "next/link";

import type { EventSummary } from "@/lib/api/types";
import { formatShortDate, formatTimeRange } from "@/lib/format";
import { t } from "@/lib/i18n/id";

export function DateBlock({ date }: { date: string }) {
  const d = formatShortDate(date);
  return (
    <div className="flex w-16 shrink-0 flex-col items-center rounded-2xl bg-brand-soft py-2 text-brand-strong">
      <span className="text-xs font-bold">{d.weekday}</span>
      <span className="tabular text-2xl leading-tight font-extrabold">{d.day}</span>
      <span className="text-xs font-bold">{d.month}</span>
    </div>
  );
}

/** One event in a list, linking to its detail page. */
export function EventRow({ event }: { event: EventSummary }) {
  const area = [event.area.kecamatan, event.area.city].filter(Boolean).join(", ");
  const full = event.remaining_slots === 0;
  return (
    <li>
      <Link
        href={`/acara/${event.id}`}
        className="group flex gap-4 rounded-[var(--radius-card)] p-3 -mx-3 hover:bg-surface"
      >
        <DateBlock date={event.date} />
        <div className="min-w-0 flex-1">
          <h3 className="text-[1.1rem] leading-snug font-bold text-ink group-hover:text-brand">{event.title}</h3>
          <p className="mt-1 flex items-center gap-1.5 text-[0.95rem] text-muted">
            <Clock className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span className="tabular">
              {formatTimeRange(event.start_time, event.end_time)} {t.common.wib}
            </span>
          </p>
          <p className="mt-0.5 flex items-start gap-1.5 text-[0.95rem] text-muted">
            <MapPin className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <span>
              {event.location_name}
              {area ? `, ${area}` : ""}
            </span>
          </p>
          <p className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm">
            <span className="text-muted">{event.unit.name}</span>
            <span
              className={`tabular rounded-full px-2.5 py-0.5 font-bold ${
                full ? "bg-sunk text-muted" : "bg-safe-soft text-safe"
              }`}
            >
              {t.events.remaining(event.remaining_slots)}
            </span>
          </p>
        </div>
      </Link>
    </li>
  );
}
