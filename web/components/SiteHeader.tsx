"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Suspense } from "react";

import { Wordmark } from "@/components/Logo";
import { useAuth } from "@/lib/auth";
import { t } from "@/lib/i18n/id";

function NavLink({ href, pathname, children }: { href: string; pathname: string | null; children: React.ReactNode }) {
  const active = pathname !== null && (href === "/" ? pathname === "/" : pathname.startsWith(href));
  return (
    <Link
      href={href}
      aria-current={active ? "page" : undefined}
      className={`inline-flex min-h-11 shrink-0 items-center rounded-full px-2.5 text-[0.95rem] font-semibold whitespace-nowrap transition-colors sm:px-3 ${
        active ? "bg-sunk text-ink" : "text-muted hover:text-ink"
      }`}
    >
      {children}
    </Link>
  );
}

function MainNav({ pathname, signedIn, isDonor }: { pathname: string | null; signedIn: boolean; isDonor: boolean }) {
  return (
    <nav
      aria-label="Utama"
      className="order-3 -mx-2.5 flex w-[calc(100%+1.25rem)] gap-0.5 overflow-x-auto sm:order-none sm:mx-0 sm:w-auto sm:gap-1"
    >
      <NavLink href="/" pathname={pathname}>
        {t.nav.home}
      </NavLink>
      <NavLink href="/acara" pathname={pathname}>
        {t.nav.events}
      </NavLink>
      {signedIn && (
        <NavLink href="/dasbor" pathname={pathname}>
          {t.nav.dashboard}
        </NavLink>
      )}
      {isDonor && (
        <NavLink href="/profil" pathname={pathname}>
          {t.nav.profile}
        </NavLink>
      )}
    </nav>
  );
}

function CurrentNav(props: { signedIn: boolean; isDonor: boolean }) {
  return <MainNav pathname={usePathname()} {...props} />;
}

export function SiteHeader() {
  const { me, loading, logout } = useAuth();
  const isDonor = me?.role === "donor";

  return (
    <header className="border-b border-line bg-paper/95">
      <a
        href="#konten"
        className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-3 focus:z-50 focus:rounded-lg focus:bg-ink focus:px-4 focus:py-2 focus:text-paper"
      >
        {t.nav.skip}
      </a>
      <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-x-4 gap-y-1 px-4 py-2 sm:px-6">
        <Link href="/" className="inline-flex min-h-11 items-center rounded-lg" aria-label={`${t.nav.brand} — beranda`}>
          <Wordmark />
        </Link>
        {/* The current path is request data, so the highlighted state streams in. */}
        <Suspense fallback={<MainNav pathname={null} signedIn={Boolean(me)} isDonor={isDonor} />}>
          <CurrentNav signedIn={Boolean(me)} isDonor={isDonor} />
        </Suspense>
        <div className="flex min-h-11 items-center gap-2">
          {loading ? (
            <span className="h-10 w-20 rounded-full bg-sunk" aria-hidden="true" />
          ) : me ? (
            <button
              type="button"
              onClick={() => void logout()}
              className="inline-flex min-h-11 items-center rounded-full px-3 font-semibold text-muted hover:text-ink"
            >
              {t.nav.logout}
            </button>
          ) : (
            <>
              <Link
                href="/masuk"
                className="inline-flex min-h-11 items-center rounded-full px-3 font-semibold text-ink hover:text-brand"
              >
                {t.nav.login}
              </Link>
              <Link
                href="/daftar"
                className="inline-flex min-h-11 items-center rounded-full bg-brand px-4 font-semibold text-white hover:bg-brand-strong"
              >
                {t.nav.register}
              </Link>
            </>
          )}
        </div>
      </div>
    </header>
  );
}
