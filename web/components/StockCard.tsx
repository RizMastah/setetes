import { StatusBadge } from "@/components/StatusBadge";
import type { BloodType, StockLevel } from "@/lib/api/types";
import { displayBloodType } from "@/lib/format";
import { t } from "@/lib/i18n/id";

const BAR: Record<StockLevel["status"], string> = {
  safe: "bg-safe-bar",
  low: "bg-low-bar",
  critical: "bg-critical",
};

interface Props {
  bloodType: BloodType;
  level: StockLevel | undefined;
  low: number;
  critical: number;
}

/**
 * One blood type on the board. The bar shows bags against a scale of twice the
 * "low" threshold, with ticks where "kritis" and "menipis" begin.
 */
export function StockCard({ bloodType, level, low, critical }: Props) {
  const scale = Math.max(low * 2, 1);
  const qty = level?.quantity ?? 0;
  const pct = Math.min(qty / scale, 1) * 100;
  const status = level?.status ?? "critical";
  const display = displayBloodType(bloodType);

  return (
    <li
      className={`flex flex-col gap-3 rounded-[var(--radius-card)] border bg-surface p-4 motion-safe:animate-fade-in ${
        status === "critical" ? "border-critical/40" : "border-line"
      }`}
    >
      <div className="flex items-start justify-between gap-2">
        <span
          className="text-[2.6rem] leading-none font-extrabold tracking-[-0.04em] text-ink tabular"
          aria-label={`Golongan darah ${display}`}
        >
          {display}
        </span>
        {level ? <StatusBadge status={status} /> : null}
      </div>

      {level ? (
        <>
          <p className="tabular text-[1.05rem] font-semibold text-ink">{t.common.bags(qty)}</p>
          <div className="relative h-2 rounded-full bg-sunk" aria-hidden="true">
            <div className={`h-full rounded-full ${BAR[status]}`} style={{ width: `${Math.max(pct, qty ? 3 : 0)}%` }} />
            <span
              className="absolute -top-1 h-4 w-px bg-ink/40"
              style={{ left: `${(critical / scale) * 100}%` }}
            />
            <span className="absolute -top-1 h-4 w-px bg-ink/40" style={{ left: `${(low / scale) * 100}%` }} />
          </div>
        </>
      ) : (
        <p className="text-[0.95rem] text-muted">{t.home.noStock}</p>
      )}
    </li>
  );
}
