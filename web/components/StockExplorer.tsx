"use client";

import { CircleCheck, Contrast, Info, Search, TriangleAlert } from "lucide-react";
import Link from "next/link";
import { useId, useState } from "react";

import type { BloodType, Component, StockLevel, StockStatus, UnitStock } from "@/lib/api/types";
import { displayBloodType, relativeTime } from "@/lib/format";
import { t } from "@/lib/i18n/id";

const TYPES: BloodType[] = ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"];
// Red cells first: it is what patients' families are most often asked to find.
const COMPONENTS: Component[] = ["PRC", "WB", "TC", "FFP"];

const STATUS_STYLE: Record<StockStatus, { text: string; Icon: typeof CircleCheck }> = {
  safe: { text: "text-safe", Icon: CircleCheck },
  low: { text: "text-low", Icon: Contrast },
  critical: { text: "text-critical", Icon: TriangleAlert },
};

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
  const name = t.components[component].plain.toLowerCase();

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

/** One blood type: always the number and a word, never colour alone. */
function StockCell({ type, level }: { type: BloodType; level: StockLevel | undefined }) {
  const display = displayBloodType(type);
  if (!level) {
    return (
      <li className="bg-surface p-4">
        <p className="text-[2.1rem] leading-none font-extrabold tracking-[-0.03em] tabular">{display}</p>
        <p className="mt-3 text-[0.95rem] text-muted">{t.home.noStock}</p>
      </li>
    );
  }
  const { text, Icon } = STATUS_STYLE[level.status];
  const critical = level.status === "critical";
  return (
    <li className={`p-4 ${critical ? "bg-critical-soft" : "bg-surface"}`}>
      <p
        className={`text-[2.1rem] leading-none font-extrabold tracking-[-0.03em] tabular ${critical ? "text-critical" : "text-ink"}`}
      >
        <span className="sr-only">Golongan </span>
        {display}
      </p>
      <p className="mt-3 text-[1.05rem] font-semibold tabular">{t.common.bags(level.quantity)}</p>
      <p className={`mt-1 flex items-center gap-1.5 text-[0.95rem] font-semibold ${text}`}>
        {critical ? (
          <span className="relative flex h-2.5 w-2.5" aria-hidden="true">
            <span className="absolute inline-flex h-full w-full rounded-full bg-critical opacity-60 motion-safe:animate-ping" />
            <span className="relative inline-flex h-2.5 w-2.5 rounded-full bg-critical" />
          </span>
        ) : (
          <Icon className="h-4 w-4" aria-hidden="true" strokeWidth={2.4} />
        )}
        {t.status[level.status]}
      </p>
    </li>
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
      <div className="mt-5 max-w-2xl">
        <p className="text-[1.3rem] leading-snug font-bold text-ink sm:text-[1.55rem]" aria-live="polite">
          <Pulse board={board} component={component} />
        </p>
        <p className="mt-2 text-muted">{t.home.pulse.help}</p>
      </div>

      <div className="mt-6 flex flex-col gap-3 sm:flex-row sm:items-end">
        <div className="flex flex-col gap-1.5 sm:w-80">
          <label htmlFor={selectId} className="font-semibold">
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
                {b.unit_name}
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

      <section aria-labelledby="papan-stok" className="mt-12 border-t border-line pt-8">
        <div className="flex flex-col gap-1 sm:flex-row sm:items-baseline sm:justify-between">
          <h2 id="papan-stok" className="text-[1.6rem] leading-tight font-extrabold tracking-tight">
            {t.home.boardTitle}
          </h2>
          {board.updated_at && (
            <p className="text-[0.95rem] text-muted" suppressHydrationWarning>
              {t.home.updated(relativeTime(board.updated_at))}
            </p>
          )}
        </div>
        <p className="mt-1 text-muted">{t.home.boardHint}</p>

        <fieldset className="mt-5">
          <legend className="mb-2 font-semibold">{t.home.componentLabel}</legend>
          <div className="grid grid-cols-2 gap-2 sm:flex sm:flex-wrap">
            {COMPONENTS.map((c) => (
              <label
                key={c}
                className="flex min-h-12 cursor-pointer items-center justify-between gap-2 rounded-[var(--radius-field)] border border-line-strong bg-surface px-3.5 font-semibold has-[:checked]:border-ink has-[:checked]:bg-ink has-[:checked]:text-paper has-[:focus-visible]:outline-3 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-brand sm:justify-start"
              >
                <input
                  type="radio"
                  name="component"
                  value={c}
                  checked={component === c}
                  onChange={() => setComponent(c)}
                  className="sr-only"
                />
                {t.components[c].plain}
                <abbr title={t.components[c].long} className="hidden text-sm font-medium no-underline opacity-70 sm:inline">
                  {t.components[c].short}
                </abbr>
              </label>
            ))}
          </div>
        </fieldset>

        {board.is_stale && (
          <p className="mt-4 flex items-start gap-2 rounded-[var(--radius-field)] bg-sunk px-3.5 py-3">
            <Info className="mt-0.5 h-5 w-5 shrink-0" aria-hidden="true" />
            {t.home.stale}
          </p>
        )}

        <ul
          className="mt-5 grid grid-cols-2 gap-px overflow-hidden rounded-[var(--radius-card)] border border-line bg-line md:grid-cols-4"
          aria-label={`${t.home.boardTitle}: ${t.components[component].plain}, ${board.unit_name}`}
        >
          {TYPES.map((type) => (
            <StockCell key={type} type={type} level={levels.find((l) => l.blood_type === type)} />
          ))}
        </ul>
        <p className="mt-3 max-w-2xl text-[0.95rem] text-muted">
          {t.home.legend(board.low_threshold, board.critical_threshold)}
        </p>
      </section>
    </>
  );
}
