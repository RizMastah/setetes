"use client";

import { CircleCheck, Search } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { DateBlock } from "@/components/EventRow";
import { RequireDonor } from "@/components/RequireDonor";
import { EmptyState, ErrorState, Skeleton } from "@/components/States";
import { donorApi } from "@/lib/api/donor";
import { errorMessage } from "@/lib/api/errors";
import type { Booking, Donation, DonorProfile, Eligibility, UrgentRequest } from "@/lib/api/types";
import { displayBloodType, formatDate, formatDateTime, formatTime } from "@/lib/format";
import { t } from "@/lib/i18n/id";

const d = t.dashboard;

/** The demo thresholds behind the answer, folded away so the answer reads first. */
function Rules({ e }: { e: Eligibility }) {
  const p = e.policy;
  return (
    <details className="group mt-5 border-t border-ink/10 pt-3 text-[0.95rem]">
      <summary className="inline-flex min-h-11 cursor-pointer items-center font-semibold text-ink/80 marker:content-none">
        <span className="mr-2 inline-block transition-transform group-open:rotate-90" aria-hidden="true">
          ›
        </span>
        {d.rulesTitle}
      </summary>
      <ul className="mt-1 list-disc pl-6 text-ink/80">
        {d.rules(p.interval_days, p.max_donations_per_12_months, p.min_age, p.max_age, p.min_weight_kg).map(
          (rule) => (
            <li key={rule}>{rule}</li>
          ),
        )}
      </ul>
      <p className="mt-2 text-muted">{d.rulesNote}</p>
    </details>
  );
}

/** The question every donor comes with: can I donate? */
function EligibilityPanel({ e }: { e: Eligibility }) {
  if (e.eligible) {
    return (
      <section aria-labelledby="kelayakan" className="rounded-[var(--radius-card)] bg-safe-soft p-5 sm:p-6">
        <h2 id="kelayakan" className="flex items-start gap-2 text-[1.45rem] leading-tight font-extrabold text-safe">
          <CircleCheck className="mt-0.5 h-7 w-7 shrink-0" aria-hidden="true" />
          {d.eligibleTitle}
        </h2>
        <p className="mt-2 text-ink">{d.eligibleBody}</p>
        <Link
          href="/acara"
          className="mt-4 inline-flex min-h-12 w-full items-center justify-center gap-2 rounded-full bg-brand px-6 font-bold text-white hover:bg-brand-strong sm:w-auto"
        >
          <Search className="h-5 w-5" aria-hidden="true" />
          {d.findEvent}
        </Link>
        <Rules e={e} />
      </section>
    );
  }

  const days = e.days_until_eligible;
  const waiting = e.next_eligible_date !== null && days !== null;
  const span = Math.max(e.policy.interval_days, days ?? 0, 1);
  const progress = waiting ? Math.round(((span - days!) / span) * 100) : 0;
  const title = waiting ? d.waitTitle(formatDate(e.next_eligible_date!), days!) : d.permanent;

  return (
    <section aria-labelledby="kelayakan" className="rounded-[var(--radius-card)] bg-sunk p-5 sm:p-6">
      <h2 id="kelayakan" className="text-[1.35rem] leading-snug font-extrabold">
        {title}
      </h2>
      {waiting && (
        <div
          role="progressbar"
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={progress}
          aria-label={title}
          className="mt-4 h-3 rounded-full bg-surface"
        >
          <div className="h-full rounded-full bg-brand" style={{ width: `${Math.max(progress, 4)}%` }} />
        </div>
      )}
      <ul className="mt-4 flex flex-col gap-1">
        {e.reasons.map((r) => (
          <li key={r}>{d.reasons[r]}</li>
        ))}
      </ul>
      <Rules e={e} />
    </section>
  );
}

function NextBooking({ booking, onCancelled }: { booking: Booking | undefined; onCancelled: () => void }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function cancel() {
    if (!booking || !window.confirm(d.cancelConfirm)) return;
    setBusy(true);
    setError(null);
    try {
      await donorApi.cancelBooking(booking.id);
      onCancelled();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section aria-labelledby="booking-berikutnya">
      <h2 id="booking-berikutnya" className="text-[1.2rem] font-extrabold tracking-tight">
        {d.nextBooking}
      </h2>
      {!booking ? (
        <p className="mt-2 text-muted">{d.noBooking}</p>
      ) : (
        <div className="mt-3 flex gap-4 rounded-[var(--radius-card)] border border-line bg-surface p-4">
          <DateBlock date={booking.event.date} />
          <div className="min-w-0 flex-1">
            <Link href={`/acara/${booking.event.id}`} className="text-[1.05rem] font-bold hover:text-brand">
              {booking.event.title}
            </Link>
            <p className="mt-1">
              <span className="tabular font-semibold">
                {formatTime(booking.slot.start_time)} {t.common.wib}
              </span>
              <span className="text-muted">, {booking.event.location_name}</span>
            </p>
            <p className="text-[0.95rem] text-muted">{booking.event.address}</p>
            {booking.can_cancel ? (
              <button
                type="button"
                onClick={cancel}
                disabled={busy}
                className="mt-3 inline-flex min-h-11 items-center rounded-full border border-line-strong px-4 font-semibold hover:bg-sunk disabled:opacity-60"
              >
                {busy ? d.cancelling : d.cancelBooking}
              </button>
            ) : (
              <p className="mt-3 text-[0.95rem] text-muted">{d.cancelClosed(formatDateTime(booking.cancel_deadline))}</p>
            )}
            {error && (
              <p role="alert" className="mt-2 font-semibold text-critical">
                {error}
              </p>
            )}
          </div>
        </div>
      )}
    </section>
  );
}

function UrgentList({ profile, initial }: { profile: DonorProfile; initial: UrgentRequest[] }) {
  const [items, setItems] = useState(initial);
  const [editing, setEditing] = useState<number | null>(null);
  const [busy, setBusy] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function respond(id: number, status: "coming" | "declined") {
    setBusy(id);
    setError(null);
    try {
      const updated = await donorApi.respond(id, status);
      setItems((prev) => prev.map((r) => (r.id === id ? updated : r)));
      setEditing(null);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(null);
    }
  }

  let content: React.ReactNode;
  if (profile.blood_type === "unknown") content = <EmptyState title={d.urgentUnknownType} />;
  else if (items.length === 0) content = <p className="text-muted">{d.urgentEmpty}</p>;
  else
    content = (
      <ul className="flex flex-col gap-3">
        {items.map((r) => {
          const answered = r.my_response && editing !== r.id;
          return (
            <li key={r.id} className="rounded-[var(--radius-card)] border border-critical/25 bg-critical-soft/60 p-4 sm:p-5">
              <p className="text-[1.08rem] leading-snug font-bold">
                {d.urgentLine(r.bags_needed, displayBloodType(r.blood_type), r.unit.name, formatDateTime(r.deadline))}
              </p>
              <p className="mt-1 text-[0.95rem] text-muted">
                {d.urgentDetail(t.components[r.component].plain, r.unit_address)}
              </p>
              {answered ? (
                <p role="status" className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-1">
                  <span className="font-semibold">
                    {r.my_response === "coming" ? d.respondedComing : d.respondedDeclined}
                  </span>
                  <button
                    type="button"
                    onClick={() => setEditing(r.id)}
                    className="inline-flex min-h-11 items-center font-semibold text-brand underline underline-offset-4"
                  >
                    {d.changeAnswer}
                  </button>
                </p>
              ) : (
                <div className="mt-4 grid grid-cols-2 gap-2 sm:flex">
                  <button
                    type="button"
                    disabled={busy === r.id}
                    onClick={() => respond(r.id, "coming")}
                    className="inline-flex min-h-12 items-center justify-center rounded-full bg-brand px-5 font-bold text-white hover:bg-brand-strong disabled:opacity-60"
                  >
                    {d.canCome}
                  </button>
                  <button
                    type="button"
                    disabled={busy === r.id}
                    onClick={() => respond(r.id, "declined")}
                    className="inline-flex min-h-12 items-center justify-center rounded-full border border-line-strong px-5 font-semibold hover:bg-sunk disabled:opacity-60"
                  >
                    {d.cannotCome}
                  </button>
                </div>
              )}
            </li>
          );
        })}
      </ul>
    );

  return (
    <section id="permintaan" aria-labelledby="permintaan-judul" className="scroll-mt-6">
      <h2 id="permintaan-judul" className="text-[1.2rem] font-extrabold tracking-tight">
        {d.urgentTitle}
      </h2>
      <p className="mt-1 mb-3 text-muted">{d.urgentIntro}</p>
      {content}
      {error && (
        <p role="alert" className="mt-3 font-semibold text-critical">
          {error}
        </p>
      )}
    </section>
  );
}

function History({ donations }: { donations: Donation[] }) {
  const completed = donations.filter((x) => x.outcome === "completed").length;
  return (
    <section aria-labelledby="riwayat">
      <h2 id="riwayat" className="text-[1.2rem] font-extrabold tracking-tight">
        {d.historyTitle}
      </h2>
      {completed > 0 && <p className="mt-1 font-semibold text-brand-strong">{d.milestone(completed)}</p>}
      {donations.length === 0 ? (
        <p className="mt-2 text-muted">{d.noHistory}</p>
      ) : (
        <ol className="mt-4 ml-1.5 border-l-2 border-line pl-5">
          {donations.map((x) => (
            <li key={x.id} className="relative pb-5 last:pb-0">
              <span
                aria-hidden="true"
                className={`absolute -left-[1.72rem] top-1.5 h-3 w-3 rounded-full ring-4 ring-paper ${
                  x.outcome === "completed" ? "bg-brand" : "bg-line-strong"
                }`}
              />
              <p className="tabular font-bold">{formatDate(x.date)}</p>
              <p>
                {x.outcome === "completed"
                  ? `${d.completed}, ${t.components[x.component].plain.toLowerCase()}${x.volume_ml ? ` ${x.volume_ml} ml` : ""}`
                  : `${d.deferred(formatDate(x.deferral_until!))} (${d.deferralReasons[x.deferral_reason] ?? ""})`}
              </p>
              <p className="text-[0.95rem] text-muted">{x.event_title ? `${x.event_title}, ${x.unit_name}` : x.unit_name}</p>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}

interface Data {
  eligibility: Eligibility;
  bookings: Booking[];
  donations: Donation[];
  urgent: UrgentRequest[];
}

function Dashboard({ profile }: { profile: DonorProfile }) {
  const [data, setData] = useState<Data | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      const [eligibility, bookings, donations, urgent] = await Promise.all([
        donorApi.eligibility(),
        donorApi.bookings(),
        donorApi.donations(),
        donorApi.urgentRequests(),
      ]);
      setData({ eligibility, bookings: bookings.results, donations: donations.results, urgent: urgent.results });
    } catch (err) {
      setError(errorMessage(err));
    }
  }, []);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void load();
  }, [load]);

  if (error) return <ErrorState message={error} onRetry={load} />;
  if (!data) {
    return (
      <div aria-busy="true" aria-label={t.common.loading} className="flex flex-col gap-4">
        <Skeleton className="h-44" />
        <Skeleton className="h-32" />
        <Skeleton className="h-32" />
      </div>
    );
  }

  const next = data.bookings.find((b) => b.status === "booked" || b.status === "checked_in");

  return (
    <div className="flex flex-col gap-10">
      <EligibilityPanel e={data.eligibility} />
      <NextBooking booking={next} onCancelled={load} />
      <UrgentList key={data.urgent.map((u) => u.id).join()} profile={profile} initial={data.urgent} />
      <History donations={data.donations} />
    </div>
  );
}

export default function DashboardPage() {
  return (
    <div className="mx-auto max-w-2xl px-4 pb-16 pt-8 sm:px-6 md:pt-12">
      <RequireDonor path="/dasbor">
        {(me) => {
          const bt = me.donor_profile.blood_type;
          return (
            <>
              <div className="mb-8 flex items-center justify-between gap-4">
                <h1 className="text-[1.85rem] leading-tight font-extrabold tracking-[-0.02em] sm:text-[2.25rem]">
                  {d.greeting(me.donor_profile.full_name.split(" ")[0])}
                </h1>
                <p className="flex shrink-0 flex-col items-center rounded-xl border border-line-strong bg-surface px-3 py-1.5 leading-none">
                  <span className="text-sm font-semibold text-muted">{d.bloodTypeShort}</span>
                  <span className="tabular mt-1 text-[1.5rem] font-extrabold text-brand">
                    {bt === "unknown" ? "?" : displayBloodType(bt)}
                  </span>
                </p>
              </div>
              <Dashboard profile={me.donor_profile} />
            </>
          );
        }}
      </RequireDonor>
    </div>
  );
}
