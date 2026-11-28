"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { Field, inputClass, PrimaryButton } from "@/components/Field";
import { ApiError } from "@/lib/api/client";
import { errorMessage } from "@/lib/api/errors";
import { useAuth } from "@/lib/auth";
import { t } from "@/lib/i18n/id";

function nextPath(): string {
  if (typeof window === "undefined") return "/dasbor";
  const next = new URLSearchParams(window.location.search).get("next");
  // Only allow same-site relative paths.
  return next && next.startsWith("/") && !next.startsWith("//") ? next : "/dasbor";
}

export default function LoginPage() {
  const { login } = useAuth();
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      await login(email.trim(), password);
      router.push(nextPath());
    } catch (err) {
      setError(err instanceof ApiError && err.status === 401 ? t.auth.badCredentials : errorMessage(err));
      setSubmitting(false);
    }
  }

  return (
    <div className="mx-auto max-w-md px-4 pb-16 pt-10 sm:px-6">
      <h1 className="text-[2rem] leading-tight font-extrabold tracking-tight">{t.auth.loginTitle}</h1>
      <p className="mt-2 text-muted">{t.auth.loginIntro}</p>

      <form onSubmit={submit} className="mt-8 flex flex-col gap-5" noValidate>
        <Field label={t.auth.email}>
          {(p) => (
            <input
              {...p}
              type="email"
              autoComplete="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className={inputClass}
            />
          )}
        </Field>
        <Field label={t.auth.password}>
          {(p) => (
            <input
              {...p}
              type="password"
              autoComplete="current-password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className={inputClass}
            />
          )}
        </Field>
        {error && (
          <p role="alert" className="font-semibold text-critical">
            {error}
          </p>
        )}
        <PrimaryButton type="submit" disabled={submitting || !email || !password}>
          {submitting ? t.auth.loggingIn : t.auth.submitLogin}
        </PrimaryButton>
      </form>

      <p className="mt-6">
        {t.auth.noAccount}{" "}
        <Link href="/daftar" className="font-bold text-brand underline underline-offset-4">
          {t.nav.register}
        </Link>
      </p>
      <div className="mt-8 rounded-[var(--radius-field)] bg-sunk p-4 text-[0.95rem] text-muted">
        <p>{t.auth.demoHint}</p>
        <p className="mt-1">{t.auth.staffHint}</p>
      </div>
    </div>
  );
}
