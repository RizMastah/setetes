import { Building2, Clock, ExternalLink, MapPin } from "lucide-react";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Suspense } from "react";

import { DateBlock } from "@/components/EventRow";
import { SlotPicker } from "@/components/SlotPicker";
import { ErrorState, Skeleton } from "@/components/States";
import { ApiError } from "@/lib/api/client";
import { errorMessage } from "@/lib/api/errors";
import { publicApi } from "@/lib/api/public";
import type { EventDetail } from "@/lib/api/types";
import { formatDayDate, formatTimeRange } from "@/lib/format";
import { t } from "@/lib/i18n/id";

async function EventContent({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  if (!/^\d+$/.test(id)) notFound();
  let event: EventDetail;
  try {
    event = await publicApi.event(id);
  } catch (err) {
    if (err instanceof ApiError && err.status === 404) notFound();
    return <ErrorState message={errorMessage(err)} />;
  }
  const area = [event.area.kelurahan, event.area.kecamatan, event.area.city].filter(Boolean).join(", ");

  return (
    <article>
      <div className="flex items-start gap-4">
        <DateBlock date={event.date} />
        <h1 className="text-[1.9rem] leading-tight font-extrabold tracking-tight md:text-[2.4rem]">{event.title}</h1>
      </div>

      <dl className="mt-8 grid gap-5 border-y border-line py-6 sm:grid-cols-3">
        <div>
          <dt className="flex items-center gap-1.5 text-[0.95rem] font-semibold text-muted">
            <Clock className="h-4 w-4" aria-hidden="true" />
            {t.event.when}
          </dt>
          <dd className="mt-1 font-semibold">
            {formatDayDate(event.date)}
            <br />
            <span className="tabular">
              {formatTimeRange(event.start_time, event.end_time)} {t.common.wib}
            </span>
          </dd>
        </div>
        <div>
          <dt className="flex items-center gap-1.5 text-[0.95rem] font-semibold text-muted">
            <MapPin className="h-4 w-4" aria-hidden="true" />
            {t.event.where}
          </dt>
          <dd className="mt-1">
            <span className="font-semibold">{event.location_name}</span>
            <br />
            {event.address}
            {area && <span className="block text-muted">{area}</span>}
            {event.map_url && (
              <a
                href={event.map_url}
                target="_blank"
                rel="noopener noreferrer"
                className="mt-1 inline-flex min-h-11 items-center gap-1.5 font-semibold text-brand underline-offset-4 hover:underline"
              >
                {t.event.openMap}
                <ExternalLink className="h-4 w-4" aria-hidden="true" />
                <span className="sr-only">(tab baru)</span>
              </a>
            )}
          </dd>
        </div>
        <div>
          <dt className="flex items-center gap-1.5 text-[0.95rem] font-semibold text-muted">
            <Building2 className="h-4 w-4" aria-hidden="true" />
            {t.event.organizer}
          </dt>
          <dd className="mt-1 font-semibold">{event.unit.name}</dd>
        </div>
      </dl>

      <div className="mt-8">
        <SlotPicker event={event} />
      </div>
    </article>
  );
}

export default function EventPage({ params }: PageProps<"/acara/[id]">) {
  return (
    <div className="mx-auto max-w-4xl px-4 pb-16 pt-6 sm:px-6 md:pt-10">
      <Link href="/acara" className="inline-flex min-h-11 items-center font-semibold text-muted hover:text-ink">
        {t.common.back}
      </Link>
      <div className="mt-2">
        <Suspense
          fallback={
            <div aria-busy="true" aria-label={t.common.loading}>
              <Skeleton className="h-16 w-3/4" />
              <Skeleton className="mt-8 h-32" />
              <div className="mt-8 grid grid-cols-2 gap-2 sm:grid-cols-4">
                {[0, 1, 2, 3].map((i) => (
                  <Skeleton key={i} className="h-16" />
                ))}
              </div>
            </div>
          }
        >
          <EventContent params={params} />
        </Suspense>
      </div>
    </div>
  );
}
