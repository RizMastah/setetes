"use client";

import { WifiOff } from "lucide-react";
import { useSyncExternalStore } from "react";

import { t } from "@/lib/i18n/id";

function subscribe(cb: () => void) {
  window.addEventListener("online", cb);
  window.addEventListener("offline", cb);
  return () => {
    window.removeEventListener("online", cb);
    window.removeEventListener("offline", cb);
  };
}

export function OfflineNotice() {
  const online = useSyncExternalStore(
    subscribe,
    () => navigator.onLine,
    () => true,
  );
  if (online) return null;
  return (
    <div role="status" className="border-b border-line bg-low-soft text-low">
      <p className="mx-auto flex max-w-6xl items-center gap-2 px-4 py-2 text-[0.95rem] font-medium sm:px-6">
        <WifiOff className="h-4 w-4 shrink-0" aria-hidden="true" />
        {t.states.offline}
      </p>
    </div>
  );
}
