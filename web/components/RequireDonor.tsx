"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect } from "react";

import { Skeleton } from "@/components/States";
import { API_URL } from "@/lib/api/client";
import type { DonorProfile, Me } from "@/lib/api/types";
import { useAuth } from "@/lib/auth";
import { t } from "@/lib/i18n/id";

/** Render children only for a logged-in donor; redirect guests to /masuk. */
export function RequireDonor({
  path,
  children,
}: {
  path: string;
  children: (me: Me & { donor_profile: DonorProfile }) => React.ReactNode;
}) {
  const { me, loading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!loading && !me) router.replace(`/masuk?next=${encodeURIComponent(path)}`);
  }, [loading, me, router, path]);

  if (loading || !me) {
    return (
      <div aria-busy="true" aria-label={t.common.loading} className="flex flex-col gap-4">
        <Skeleton className="h-10 w-64" />
        <Skeleton className="h-44" />
        <Skeleton className="h-28" />
      </div>
    );
  }
  if (!me.donor_profile) {
    return (
      <div className="rounded-[var(--radius-card)] border border-line bg-surface p-6">
        <p>{t.dashboard.staffNotice}</p>
        <Link
          href={API_URL.replace(/\/api\/v1$/, "/admin/")}
          className="mt-4 inline-flex min-h-11 items-center rounded-full bg-ink px-5 font-bold text-paper"
        >
          {t.dashboard.openAdmin}
        </Link>
      </div>
    );
  }
  return <>{children(me as Me & { donor_profile: DonorProfile })}</>;
}
