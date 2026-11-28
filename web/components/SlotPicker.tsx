"use client";

import { CircleCheck, Info } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";

import { donorApi } from "@/lib/api/donor";
import { errorMessage } from "@/lib/api/errors";
import type { Booking, EventDetail } from "@/lib/api/types";
import { useAuth } from "@/lib/auth";
import { formatDate, formatTime } from "@/lib/format";
import { t } from "@/lib/i18n/id";

function todayInJakarta(): string {
  return new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Jakarta" }).format(new Date());
}

export function SlotPicker({ event }: { event: EventDetail }) {
  const { me, loading } = useAuth();
  const [selected, setSelected] = useState<number | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [booked, setBooked] = useState<Booking | null>(null);
  const [existing, setExisting] = useState<Booking | null>(null);
  const [slots, setSlots] = useState(event.slots);

  const profile = me?.donor_profile ?? null;

  useEffect(() => {
    if (!profile) return;
    let live = true;
    donorApi
      .bookings()
      .then(({ results }) => {
        if (!live) return;
        setExisting(
          results.find((b) => b.event.id === event.id && (b.status === "booked" || b.status === "checked_in")) ??
            null,
        );
      })
      .catch(() => {});
    return () => {
      live = false;
    };
  }, [profile, event.id]);

  const isPast = event.date < todayInJakarta() || event.status !== "published";
  const allFull = slots.every((s) => s.is_full);
  const notEligible =
    profile && (profile.next_eligible_date === null || profile.next_eligible_date > event.date)
      ? t.event.notEligible(profile.next_eligible_date ? formatDate(profile.next_eligible_date) : null)
      : null;

  let blocker: React.ReactNode = null;
  if (isPast) blocker = t.event.past;
  else if (allFull) blocker = t.event.full;
  else if (!loading && !me)
    blocker = (
      <>
        {t.event.needLogin}{" "}
        <Link href={`/masuk?next=/acara/${event.id}`} className="font-bold text-brand underline underline-offset-4">
          {t.nav.login}
        </Link>
      </>
    );
  else if (me && !profile) blocker = t.dashboard.staffNotice;
  else if (existing)
    blocker = (
      <>
        {t.event.alreadyBooked}{" "}
        <Link href="/dasbor" className="font-bold text-brand underline underline-offset-4">
          {t.event.goDashboard}
        </Link>
      </>
    );
  else if (notEligible) blocker = notEligible;

  async function book() {
    if (selected === null) {
      setError(t.event.pickSlot);
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      const booking = await donorApi.book(selected);
      setBooked(booking);
      setSlots((prev) =>
        prev.map((s) =>
          s.id === selected ? { ...s, remaining: s.remaining - 1, is_full: s.remaining - 1 === 0 } : s,
        ),
      );
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setSubmitting(false);
    }
  }

  if (booked) {
    return (
      <div role="status" className="rounded-[var(--radius-card)] border border-safe/30 bg-safe-soft p-5">
        <p className="flex items-start gap-2 text-lg font-bold text-safe">
          <CircleCheck className="mt-0.5 h-6 w-6 shrink-0" aria-hidden="true" />
          {t.event.booked}
        </p>
        <p className="mt-1 text-ink">
          {formatDate(event.date)}, {formatTime(booked.slot.start_time)} {t.common.wib}. {t.event.bookedHint}
        </p>
        <Link
          href="/dasbor"
          className="mt-4 inline-flex min-h-11 items-center rounded-full bg-ink px-5 font-bold text-paper"
        >
          {t.event.goDashboard}
        </Link>
      </div>
    );
  }

  const disabled = Boolean(blocker) || loading;
  const selectedSlot = slots.find((s) => s.id === selected);

  return (
    <div>
      <fieldset disabled={disabled}>
        <legend className="text-xl font-extrabold tracking-tight">{t.event.slotsTitle}</legend>
        <div className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-4">
          {slots.map((slot) => (
            <label
              key={slot.id}
              className={`flex min-h-16 cursor-pointer flex-col justify-center rounded-2xl border-2 px-4 py-2 has-[:focus-visible]:outline-3 has-[:focus-visible]:outline-brand ${
                slot.is_full
                  ? "cursor-not-allowed border-line bg-sunk text-muted"
                  : selected === slot.id
                    ? "border-brand bg-brand-soft"
                    : "border-line bg-surface hover:border-line-strong"
              } ${disabled ? "cursor-not-allowed opacity-70" : ""}`}
            >
              <input
                type="radio"
                name="slot"
                value={slot.id}
                className="sr-only"
                disabled={slot.is_full}
                checked={selected === slot.id}
                onChange={() => {
                  setSelected(slot.id);
                  setError(null);
                }}
              />
              <span className="tabular text-lg font-extrabold">{formatTime(slot.start_time)}</span>
              <span className="tabular text-sm font-medium">{t.event.slotRemaining(slot.remaining, slot.capacity)}</span>
            </label>
          ))}
        </div>
      </fieldset>

      {blocker && (
        <p className="mt-4 flex items-start gap-2 rounded-[var(--radius-field)] bg-sunk px-3.5 py-3">
          <Info className="mt-0.5 h-5 w-5 shrink-0" aria-hidden="true" />
          <span>{blocker}</span>
        </p>
      )}
      {error && (
        <p role="alert" className="mt-4 font-semibold text-critical">
          {error}
        </p>
      )}
      {/* When booking is not possible the message above explains why; no dead button. */}
      {!blocker && (
      <button
        type="button"
        onClick={book}
        disabled={loading || submitting}
        className="mt-5 inline-flex min-h-12 w-full items-center justify-center rounded-full bg-brand px-6 text-lg font-bold text-white hover:bg-brand-strong disabled:cursor-not-allowed disabled:bg-line-strong disabled:text-ink/60 sm:w-auto"
      >
        {submitting
          ? t.event.booking
          : selectedSlot
            ? t.event.bookAt(formatTime(selectedSlot.start_time))
            : t.event.book}
      </button>
      )}
    </div>
  );
}
