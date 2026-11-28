import { HeartHandshake } from "lucide-react";
import Link from "next/link";
import { connection } from "next/server";
import { Suspense } from "react";

import { EventRow } from "@/components/EventRow";
import { EmptyState, ErrorState, Skeleton } from "@/components/States";
import { StockExplorer } from "@/components/StockExplorer";
import { errorMessage, settle } from "@/lib/api/errors";
import { publicApi } from "@/lib/api/public";
import { t } from "@/lib/i18n/id";

async function StockSection() {
  await connection();
  const res = await settle(publicApi.stockBoard());
  if (!res.ok) {
    return (
      <div className="mt-8">
        <ErrorState message={errorMessage(res.error)} />
      </div>
    );
  }
  return <StockExplorer boards={res.data} />;
}

function StockSkeleton() {
  return (
    <div className="mt-6" aria-busy="true" aria-label={t.common.loading}>
      <Skeleton className="h-9 w-full max-w-2xl" />
      <Skeleton className="mt-3 h-5 w-80 max-w-full" />
      <div className="mt-6 flex flex-col gap-3 sm:flex-row">
        <Skeleton className="h-12 w-72 max-w-full" />
        <Skeleton className="h-12 w-48" />
      </div>
      <div className="mt-12 grid grid-cols-2 gap-3 md:grid-cols-4">
        {Array.from({ length: 8 }, (_, i) => (
          <Skeleton key={i} className="h-36 rounded-[var(--radius-card)]" />
        ))}
      </div>
    </div>
  );
}

async function UpcomingEvents() {
  await connection();
  const res = await settle(publicApi.events({}, 3));
  if (!res.ok) return <ErrorState message={errorMessage(res.error)} />;
  const { results } = res.data;
  if (!results.length) return <EmptyState title={t.events.empty} />;
  return (
    <ul className="flex flex-col gap-2">
      {results.map((e) => (
        <EventRow key={e.id} event={e} />
      ))}
    </ul>
  );
}

export default function HomePage() {
  return (
    <div className="mx-auto max-w-6xl px-4 pb-16 pt-8 sm:px-6 md:pt-12">
      <h1 className="max-w-3xl text-display font-extrabold text-ink">{t.home.title}</h1>

      <Suspense fallback={<StockSkeleton />}>
        <StockSection />
      </Suspense>

      <div className="mt-16 grid gap-12 lg:grid-cols-[1.4fr_1fr]">
        <section aria-labelledby="acara-terdekat">
          <div className="flex items-baseline justify-between gap-4 border-t border-line pt-6">
            <h2 id="acara-terdekat" className="text-2xl font-extrabold tracking-tight">
              {t.home.upcomingTitle}
            </h2>
            <Link href="/acara" className="inline-flex min-h-11 items-center font-semibold text-brand hover:underline">
              {t.home.seeAllEvents}
            </Link>
          </div>
          <div className="mt-4">
            <Suspense
              fallback={
                <div className="flex flex-col gap-4" aria-busy="true">
                  {[0, 1, 2].map((i) => (
                    <Skeleton key={i} className="h-24" />
                  ))}
                </div>
              }
            >
              <UpcomingEvents />
            </Suspense>
          </div>
        </section>

        <section aria-labelledby="kenapa-donor" className="lg:pt-6">
          <h2 id="kenapa-donor" className="flex items-center gap-2 text-2xl font-extrabold tracking-tight">
            <HeartHandshake className="h-6 w-6 text-brand" aria-hidden="true" />
            {t.home.whyTitle}
          </h2>
          <dl className="mt-5 flex flex-col gap-5">
            {t.home.why.map((item) => (
              <div key={item.title} className="border-l-2 border-brand/30 pl-4">
                <dt className="font-bold">{item.title}</dt>
                <dd className="mt-1 text-muted">{item.body}</dd>
              </div>
            ))}
          </dl>
        </section>
      </div>
    </div>
  );
}
