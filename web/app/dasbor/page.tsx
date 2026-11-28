"use client";

import { CalendarClock, CircleCheck, Clock, HeartPulse, MapPin, Search } from "lucide-react";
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

function EligibilityCard({ e }: { e: Eligibility }) {
  if (e.eligible) {
    return (
      <section aria-labelledby="kelayakan" className="rounded-[var(--radius-card)] border border-safe/30 bg-safe-soft p-5 md:p-6">
        <h2 id="kelayakan" className="flex items-start gap-2 text-[1.5rem] leading-tight font-extrabold text-safe">
          <CircleCheck className="mt-1 h-6 w-6 shrink-0" aria-hidden="true" />
          {d.eligibleTitle}
        </h2>
        <p className="mt-2 max-w-xl text-ink">{d.eligibleBody}</p>
        <Link
          href="/acara"
          className="mt-4 inline-flex min-h-12 items-center gap-2 rounded-full bg-brand px-6 font-bold text-white hover:bg-brand-strong"
        >
          <Search className="h-5 w-5" aria-hidden="true" />
          {d.findEvent}
        </Link>
        <Rules e={e} />
      </section>
    );
  }

  const days = e.days_until_eligible;
  const waiting = e.next_eligible_date && days !== null;
  const span = Math.max(e.policy.interval_days, days ?? 0, 1);
  const progress = waiting ? Math.round(((span - days!) / span) * 100) : 0;

  return (
    <section aria-labelledby="kelayakan" className="rounded-[var(--radius-card)] border border-line bg-surface p-5 md:p-6">
      <h2 id="kelayakan" className="text-[1.5rem] leading-tight font-extrabold">
        {waiting ? d.waitTitle(formatDate(e.next_eligible_date!), days!) : d.permanent}
      </h2>
      {waiting && (
        <div className="mt-4">
          <div
            role="progressbar"
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={progress}
            aria-label={d.waitTitle(formatDate(e.next_eligible_date!), days!)}
            className="h-3 rounded-full bg-sunk"
          >
            <div className="h-full rounded-full bg-brand" style={{ width: `${Math.max(progress, 4)}%` }} />
          </div>
        </div>
      )}
      <ul className="mt-4 flex flex-col gap-1">
        {e.reasons.map((r) => (
          <li key={r} className="text-ink">
            {d.reasons[r]}
          </li>
        ))}
      </ul>
      <Rules e={e} />
    </section>
  );
}

function Rules({ e }: { e: Eligibility }) {
  const p = e.policy;
  return (
    <p className="mt-4 text-[0.9rem] text-muted">
      {d.rules(p.interval_days, p.max_donations_per_12_months, p.min_age, p.max_age, p.min_weight_kg)}{" "}
      <span className="font-semibold">({t.common.configurable.toLowerCase()})</span>
    </p>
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
    <section aria-labelledby="booking-berikutnya" className="rounded-[var(--radius-card)] border border-line bg-surface p-5">
      <h2 id="booking-berikutnya" className="flex items-center gap-2 text-lg font-extrabold">
        <CalendarClock className="h-5 w-5 text-brand" aria-hidden="true" />
        {d.nextBooking}
      </h2>
      {!booking ? (
        <p className="mt-2 text-muted">{d.noBooking}</p>
      ) : (
        <div className="mt-4 flex gap-4">
          <DateBlock date={booking.event.date} />
          <div className="min-w-0">
            <Link href={`/acara/${booking.event.id}`} className="font-bold hover:text-brand">
              {booking.event.title}
            </Link>
            <p className="mt-1 flex items-center gap-1.5 text-[0.95rem] text-muted">
              <Clock className="h-4 w-4" aria-hidden="true" />
              <span className="tabular">
                {formatTime(booking.slot.start_time)} {t.common.wib}
              </span>
            </p>
            <p className="mt-0.5 flex items-start gap-1.5 text-[0.95rem] text-muted">
              <MapPin className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              {booking.event.location_name}, {booking.event.address}
            </p>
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
              <p className="mt-3 text-[0.9rem] text-muted">{d.cancelClosed(formatDateTime(booking.cancel_deadline))}</p>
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

function History({ donations }: { donations: Donation[] }) {
  const completed = donations.filter((x) => x.outcome === "completed").length;
  return (
    <section aria-labelledby="riwayat">
      <h2 id="riwayat" className="text-xl font-extrabold tracking-tight">
        {d.historyTitle}
      </h2>
      {completed > 0 && (
        <p className="mt-2 inline-flex items-center gap-2 rounded-full bg-brand-soft px-3 py-1 font-bold text-brand-strong">
          <HeartPulse className="h-4 w-4" aria-hidden="true" />
          {d.milestone(completed)}
        </p>
      )}
      {donations.length === 0 ? (
        <p className="mt-3 text-muted">{d.noHistory}</p>
      ) : (
        <ol className="mt-4 border-l-2 border-line pl-5">
          {donations.map((x) => (
            <li key={x.id} className="relative pb-5 last:pb-0">
              <span
                aria-hidden="true"
                className={`absolute -left-[1.72rem] top-1.5 h-3 w-3 rounded-full ring-4 ring-paper ${
                  x.outcome === "completed" ? "bg-brand" : "bg-line-strong"
                }`}
              />
              <p className="tabular font-bold">{formatDate(x.date)}</p>
              <p className="text-[0.95rem] text-muted">
                {x.event_title ?? x.unit_name}
                {x.event_title ? `, ${x.unit_name}` : ""}
              </p>
              <p className="text-[0.95rem]">
                {x.outcome === "completed"
                  ? `${d.completed}, ${t.components[x.component].short}${x.volume_ml ? ` ${x.volume_ml} ml` : ""}`
                  : `${d.deferred(formatDate(x.deferral_until!))} (${d.deferralReasons[x.deferral_reason] ?? ""})`}
              </p>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}

function UrgentList({ profile, initial }: { profile: DonorProfile; initial: UrgentRequest[] }) {
  const [items, setItems] = useState(initial);
  const [busy, setBusy] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function respond(id: number, status: "coming" | "declined") {
    setBusy(id);
    setError(null);
    try {
      const updated = await donorApi.respond(id, status);
      setItems((prev) => prev.map((r) => (r.id === id ? updated : r)));
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(null);
    }
  }

  return (
    <section id="permintaan" aria-labelledby="permintaan-judul" className="scroll-mt-6">
      <h2 id="permintaan-judul" className="text-xl font-extrabold tracking-tight">
        {d.urgentTitle}
      </h2>
      <p className="mt-1 text-muted">{d.urgentIntro}</p>
      {profile.blood_type === "unknown" ? (
        <div className="mt-4">
          <EmptyState title={d.urgentUnknownType} />
        </div>
      ) : items.length === 0 ? (
        <div className="mt-4">
          <EmptyState title={d.urgentEmpty} />
        </div>
      ) : (
        <ul className="mt-4 flex flex-col gap-3">
          {items.map((r) => (
            <li key={r.id} className="rounded-[var(--radius-card)] border border-critical/30 bg-surface p-5">
              <p className="text-[1.1rem] font-bold">
                {d.urgentLine(r.bags_needed, displayBloodType(r.blood_type), r.unit.name, formatDateTime(r.deadline))}
              </p>
              <p className="mt-1 text-[0.95rem] text-muted">
                {t.components[r.component].long}. {r.unit_address}
              </p>
              {r.my_response ? (
                <p role="status" className="mt-3 font-semibold">
                  {r.my_response === "coming" ? d.respondedComing : d.respondedDeclined}
                </p>
              ) : (
                <div className="mt-4 flex flex-wrap gap-2">
                  <button
                    type="button"
                    disabled={busy === r.id}
                    onClick={() => respond(r.id, "coming")}
                    className="inline-flex min-h-11 items-center rounded-full bg-brand px-5 font-bold text-white hover:bg-brand-strong disabled:opacity-60"
                  >
                    {d.canCome}
                  </button>
                  <button
                    type="button"
                    disabled={busy === r.id}
                    onClick={() => respond(r.id, "declined")}
                    className="inline-flex min-h-11 items-center rounded-full border border-line-strong px-5 font-semibold hover:bg-sunk disabled:opacity-60"
                  >
                    {d.cannotCome}
                  </button>
                </div>
              )}
            </li>
          ))}
        </ul>
      )}
      {error && (
        <p role="alert" className="mt-3 font-semibold text-critical">
          {error}
        </p>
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
      </div>
    );
  }

  const next = data.bookings.find((b) => b.status === "booked" || b.status === "checked_in");

  return (
    <div className="grid gap-8 lg:grid-cols-[1.25fr_1fr]">
      <div className="flex flex-col gap-6">
        <EligibilityCard e={data.eligibility} />
        <NextBooking booking={next} onCancelled={load} />
        <UrgentList key={data.urgent.map((u) => u.id).join()} profile={profile} initial={data.urgent} />
      </div>
      <History donations={data.donations} />
    </div>
  );
}

export default function DashboardPage() {
  return (
    <div className="mx-auto max-w-6xl px-4 pb-16 pt-8 sm:px-6 md:pt-12">
      <RequireDonor path="/dasbor">
        {(me) => (
          <>
            <h1 className="text-[2rem] leading-tight font-extrabold tracking-tight md:text-[2.5rem]">
              {d.greeting(me.donor_profile.full_name.split(" ")[0])}
            </h1>
            <p className="mt-1 mb-8 text-muted">
              {t.auth.bloodType}:{" "}
              <span className="font-bold text-ink tabular">
                {me.donor_profile.blood_type === "unknown"
                  ? t.auth.unknownType
                  : displayBloodType(me.donor_profile.blood_type)}
              </span>
            </p>
            <Dashboard profile={me.donor_profile} />
          </>
        )}
      </RequireDonor>
    </div>
  );
}

