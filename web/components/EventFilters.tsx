"use client";

import { SlidersHorizontal } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useState, useTransition } from "react";

import { publicApi } from "@/lib/api/public";
import type { Region } from "@/lib/api/types";
import { t } from "@/lib/i18n/id";

interface Props {
  cities: Region[];
  initial: { city?: string; kecamatan?: string; date_from?: string; date_to?: string };
}

const field =
  "min-h-12 w-full rounded-[var(--radius-field)] border border-line-strong bg-surface px-3 text-base font-medium";

export function EventFilters({ cities, initial }: Props) {
  const router = useRouter();
  const [pending, start] = useTransition();
  const [city, setCity] = useState(initial.city ?? "");
  const [kecamatan, setKecamatan] = useState(initial.kecamatan ?? "");
  const [kecamatans, setKecamatans] = useState<Region[]>([]);
  const [from, setFrom] = useState(initial.date_from ?? "");
  const [to, setTo] = useState(initial.date_to ?? "");
  const activeCount = [initial.city, initial.date_from, initial.date_to].filter(Boolean).length;
  // On phones the filters start folded so the list is visible first.
  const [open, setOpen] = useState(activeCount > 0);

  useEffect(() => {
    if (!city) return;
    let live = true;
    publicApi
      .regions({ level: "kecamatan", parent: Number(city) })
      .then((rows) => live && setKecamatans(rows))
      .catch(() => live && setKecamatans([]));
    return () => {
      live = false;
    };
  }, [city]);

  function apply(e: React.FormEvent) {
    e.preventDefault();
    const q = new URLSearchParams();
    if (city) q.set("city", city);
    if (city && kecamatan) q.set("kecamatan", kecamatan);
    if (from) q.set("date_from", from);
    if (to) q.set("date_to", to);
    start(() => router.push(`/acara${q.size ? `?${q}` : ""}`));
  }

  function reset() {
    setCity("");
    setKecamatan("");
    setFrom("");
    setTo("");
    start(() => router.push("/acara"));
  }

  return (
    <div>
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
        aria-controls="filter-acara"
        className="inline-flex min-h-12 items-center gap-2 rounded-full border border-line-strong bg-surface px-5 font-semibold sm:hidden"
      >
        <SlidersHorizontal className="h-5 w-5" aria-hidden="true" />
        {t.events.filterToggle(activeCount)}
      </button>
    <form
      id="filter-acara"
      onSubmit={apply}
      className={`${open ? "mt-4 grid" : "hidden"} gap-3 sm:mt-0 sm:grid sm:grid-cols-2 sm:items-end`}
    >
      <div className="flex flex-col gap-1.5">
        <label htmlFor="f-city" className="text-[0.95rem] font-semibold">
          {t.events.filterCity}
        </label>
        <select
          id="f-city"
          className={field}
          value={city}
          onChange={(e) => {
            setCity(e.target.value);
            setKecamatan("");
            setKecamatans([]);
          }}
        >
          <option value="">{t.common.all}</option>
          {cities.map((c) => (
            <option key={c.id} value={c.id}>
              {c.name}
            </option>
          ))}
        </select>
      </div>
      <div className="flex flex-col gap-1.5">
        <label htmlFor="f-kec" className="text-[0.95rem] font-semibold">
          {t.events.filterKecamatan}
        </label>
        <select
          id="f-kec"
          className={`${field} disabled:opacity-60`}
          value={kecamatan}
          disabled={!city}
          onChange={(e) => setKecamatan(e.target.value)}
        >
          <option value="">{t.common.all}</option>
          {kecamatans.map((k) => (
            <option key={k.id} value={k.id}>
              {k.name}
            </option>
          ))}
        </select>
      </div>
      <div className="flex flex-col gap-1.5">
        <label htmlFor="f-from" className="text-[0.95rem] font-semibold">
          {t.events.filterFrom}
        </label>
        <input id="f-from" type="date" className={field} value={from} onChange={(e) => setFrom(e.target.value)} />
      </div>
      <div className="flex flex-col gap-1.5">
        <label htmlFor="f-to" className="text-[0.95rem] font-semibold">
          {t.events.filterTo}
        </label>
        <input id="f-to" type="date" className={field} value={to} min={from} onChange={(e) => setTo(e.target.value)} />
      </div>
      <div className="flex gap-2 sm:col-span-2">
        <button
          type="submit"
          disabled={pending}
          className="inline-flex min-h-12 flex-1 items-center justify-center rounded-full bg-ink px-5 font-bold text-paper hover:bg-ink/85 disabled:opacity-60 sm:flex-none"
        >
          {t.events.applyFilter}
        </button>
        <button
          type="button"
          onClick={reset}
          className="inline-flex min-h-12 items-center justify-center rounded-full border border-line-strong px-4 font-semibold hover:bg-sunk"
        >
          {t.events.resetFilter}
        </button>
      </div>
    </form>
    </div>
  );
}
