"use client";

import { Clock, Info, Search } from "lucide-react";
import Link from "next/link";
import { useId, useState } from "react";

import { StockCard } from "@/components/StockCard";
import type { BloodType, Component, UnitStock } from "@/lib/api/types";
import { displayBloodType, relativeTime } from "@/lib/format";
import { t } from "@/lib/i18n/id";

const TYPES: BloodType[] = ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"];
const COMPONENTS: Component[] = ["WB", "PRC", "TC", "FFP"];

function TypeChip({ type, tone }: { type: string; tone: "critical" | "low" }) {
  return (
    <span
      className={`mx-0.5 inline-block rounded-lg px-2 py-0.5 align-baseline tabular ${
        tone === "critical" ? "bg-critical text-white" : "bg-low-soft text-low"
      }`}
    >
      {displayBloodType(type)}
    </span>
  );
}

/** The current state in one sentence: which types are critical (or low) right now. */
function Pulse({ board, component }: { board: UnitStock; component: Component }) {
  const levels = board.levels.filter((l) => l.component === component);
  const ofStatus = (status: "critical" | "low") =>
    levels
      .filter((l) => l.status === status)
      .map((l) => l.blood_type)
      .sort((a, b) => TYPES.indexOf(a) - TYPES.indexOf(b));
  const critical = ofStatus("critical");
  const low = ofStatus("low");
  const name = t.components[component].short;

  if (!critical.length && !low.length) return <>{t.home.pulse.safe(name, board.unit_name)}</>;
  const tone = critical.length ? "critical" : "low";
  const types = critical.length ? critical : low;
  const copy = t.home.pulse[tone];
  return (
    <>
      {copy.before(name)}
      {types.map((type, i) => (
        <span key={type}>
          {i > 0 && (i === types.length - 1 ? " dan " : ", ")}
          <TypeChip type={type} tone={tone} />
        </span>
      ))}
      {copy.after(board.unit_name)}
    </>
  );
}

export function StockExplorer({ boards }: { boards: UnitStock[] }) {
  // Start on a unit with fresh data; stale boards stay selectable.
  const [unitId, setUnitId] = useState((boards.find((b) => !b.is_stale) ?? boards[0])?.unit_id);
  const [component, setComponent] = useState<Component>("PRC");
  const selectId = useId();
  const board = boards.find((b) => b.unit_id === unitId) ?? boards[0];
  if (!board) return null;

  const levels = board.levels.filter((l) => l.component === component);

  return (
    <>
      <div className="mt-6 max-w-3xl">
        <p className="text-[1.35rem] leading-snug font-bold text-ink sm:text-[1.6rem]" aria-live="polite">
          <Pulse board={board} component={component} />
        </p>
        <p className="mt-2 text-muted">{t.home.pulse.help}</p>
      </div>

      <div className="mt-6 flex flex-col gap-3 sm:flex-row sm:items-end">
        <div className="flex flex-col gap-1.5">
          <label htmlFor={selectId} className="text-[0.95rem] font-semibold">
            {t.home.regionLabel}
          </label>
          <select
            id={selectId}
            value={board.unit_id}
            onChange={(e) => setUnitId(Number(e.target.value))}
            className="min-h-12 rounded-[var(--radius-field)] border border-line-strong bg-surface px-3 pr-9 text-base font-medium"
          >
            {boards.map((b) => (
              <option key={b.unit_id} value={b.unit_id}>
                {b.unit_name} — {b.city}
              </option>
            ))}
          </select>
        </div>
        <Link
          href="/acara"
          className="inline-flex min-h-12 items-center justify-center gap-2 rounded-full bg-brand px-6 font-bold text-white hover:bg-brand-strong"
        >
          <Search className="h-5 w-5" aria-hidden="true" />
          {t.home.findEvents}
        </Link>
      </div>

      <section aria-labelledby="papan-stok" className="mt-12">
        <div className="flex flex-col gap-4 border-t border-line pt-6 md:flex-row md:items-end md:justify-between">
          <div>
            <h2 id="papan-stok" className="text-2xl font-extrabold tracking-tight">
              {t.home.boardTitle}
            </h2>
            <p className="mt-1 max-w-xl text-muted">{t.home.boardHint}</p>
          </div>
          <fieldset>
            <legend className="sr-only">{t.home.componentLabel}</legend>
            <div className="inline-flex rounded-full border border-line-strong bg-surface p-1">
              {COMPONENTS.map((c) => (
                <label
                  key={c}
                  title={t.components[c].long}
                  className="relative inline-flex min-h-11 min-w-14 cursor-pointer items-center justify-center rounded-full px-3 text-[0.95rem] font-bold text-muted has-[:checked]:bg-ink has-[:checked]:text-paper has-[:focus-visible]:outline-3 has-[:focus-visible]:outline-brand"
                >
                  <input
                    type="radio"
                    name="component"
                    value={c}
                    checked={component === c}
                    onChange={() => setComponent(c)}
                    className="sr-only"
                  />
                  {t.components[c].short}
                </label>
              ))}
            </div>
          </fieldset>
        </div>

        <p className="mt-4 text-[0.95rem] text-muted">
          <span className="font-semibold text-ink">{t.components[component].long}</span>
          {". "}
          {t.home.thresholds(board.low_threshold, board.critical_threshold)}
        </p>

        {board.updated_at && (
          <p className="mt-2 flex items-center gap-1.5 text-[0.95rem] text-muted" suppressHydrationWarning>
            <Clock className="h-4 w-4" aria-hidden="true" />
            {t.home.updated(board.unit_name, relativeTime(board.updated_at))}
          </p>
        )}
        {board.is_stale && (
          <p className="mt-3 flex items-start gap-2 rounded-[var(--radius-field)] border border-line-strong bg-sunk px-3 py-2.5 text-[0.95rem]">
            <Info className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            {t.home.stale}
          </p>
        )}

        <ul className="mt-5 grid grid-cols-2 gap-3 md:grid-cols-4">
          {TYPES.map((type) => (
            <StockCard
              key={`${board.unit_id}-${component}-${type}`}
              bloodType={type}
              level={levels.find((l) => l.blood_type === type)}
              low={board.low_threshold}
              critical={board.critical_threshold}
            />
          ))}
        </ul>
      </section>
    </>
  );
}
