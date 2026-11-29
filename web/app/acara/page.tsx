import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";

import { EventFilters } from "@/components/EventFilters";
import { EventList, EventRow } from "@/components/EventRow";
import { EmptyState, ErrorState, LoadingNote, Skeleton } from "@/components/States";
import { errorMessage, settle } from "@/lib/api/errors";
import { type EventFilters as Filters, publicApi } from "@/lib/api/public";
import { t } from "@/lib/i18n/id";

export const metadata: Metadata = { title: t.events.title };

type SearchParams = Promise<Record<string, string | string[] | undefined>>;

function pick(params: Awaited<SearchParams>): Filters {
  const one = (k: string) => {
    const v = params[k];
    return typeof v === "string" && v ? v : undefined;
  };
  return {
    city: one("city"),
    kecamatan: one("kecamatan"),
    date_from: one("date_from"),
    date_to: one("date_to"),
    page: one("page"),
  };
}

async function EventsContent({ searchParams }: { searchParams: SearchParams }) {
  const filters = pick(await searchParams);
  const res = await settle(Promise.all([publicApi.regions({ level: "city" }), publicApi.events(filters)]));
  if (!res.ok) return <ErrorState message={errorMessage(res.error)} />;
  const [cities, events] = res.data;
  const page = Number(filters.page ?? 1);
  const pageHref = (n: number) => {
    const q = new URLSearchParams(
      Object.entries({ ...filters, page: String(n) }).filter((e): e is [string, string] => Boolean(e[1])),
    );
    return `/acara?${q}`;
  };
  return (
    <>
      <EventFilters cities={cities} initial={filters} />
      <p className="mt-8 border-t border-line pt-5 text-[0.95rem] font-semibold text-muted" aria-live="polite">
        {t.events.count(events.count)}
      </p>
      {events.results.length ? (
        <div className="mt-3">
          <EventList>
          {events.results.map((e) => (
            <EventRow key={e.id} event={e} />
          ))}
          </EventList>
        </div>
      ) : (
        <div className="mt-3">
          <EmptyState title={t.events.empty} hint={t.events.emptyHint} />
        </div>
      )}
      {(events.previous || events.next) && (
        <nav aria-label="Halaman" className="mt-6 flex gap-3">
          {events.previous && (
            <Link
              href={pageHref(page - 1)}
              className="inline-flex min-h-11 items-center rounded-full border border-line-strong px-4 font-semibold"
            >
              {t.events.previous}
            </Link>
          )}
          {events.next && (
            <Link
              href={pageHref(page + 1)}
              className="inline-flex min-h-11 items-center rounded-full border border-line-strong px-4 font-semibold"
            >
              {t.events.nextPage}
            </Link>
          )}
        </nav>
      )}
    </>
  );
}

export default function EventsPage({ searchParams }: PageProps<"/acara">) {
  return (
    <div className="mx-auto max-w-3xl px-4 pb-16 pt-8 sm:px-6 md:pt-12">
      <h1 className="text-[1.85rem] leading-tight font-extrabold tracking-[-0.02em] sm:text-[2.4rem]">
        {t.events.title}
      </h1>
      <p className="mt-2 max-w-xl text-muted">{t.events.intro}</p>
      <div className="mt-8">
        <Suspense
          fallback={
            <div aria-busy="true">
              <LoadingNote text={t.common.loadingEvents} slow />
              <Skeleton className="h-20" />
              <div className="mt-10 flex flex-col gap-4">
                {[0, 1, 2, 3].map((i) => (
                  <Skeleton key={i} className="h-24" />
                ))}
              </div>
            </div>
          }
        >
          <EventsContent searchParams={searchParams} />
        </Suspense>
      </div>
    </div>
  );
}
