import { CircleCheck, Contrast, TriangleAlert } from "lucide-react";

import type { StockStatus } from "@/lib/api/types";
import { t } from "@/lib/i18n/id";

const STYLES: Record<StockStatus, { cls: string; Icon: typeof CircleCheck }> = {
  safe: { cls: "bg-safe-soft text-safe", Icon: CircleCheck },
  low: { cls: "bg-low-soft text-low", Icon: Contrast },
  critical: { cls: "bg-critical text-white motion-safe:animate-critical-pulse", Icon: TriangleAlert },
};

/** Stock status — always icon + label, never colour alone. */
export function StatusBadge({ status }: { status: StockStatus }) {
  const { cls, Icon } = STYLES[status];
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-sm font-bold ${cls}`}>
      <Icon className="h-4 w-4" aria-hidden="true" strokeWidth={2.4} />
      {t.status[status]}
    </span>
  );
}
