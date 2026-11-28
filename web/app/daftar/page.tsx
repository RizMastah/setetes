"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useRef, useState } from "react";

import { Field, inputClass, PrimaryButton, SecondaryButton } from "@/components/Field";
import { RegionSelect } from "@/components/RegionSelect";
import { ApiError } from "@/lib/api/client";
import { authApi } from "@/lib/api/donor";
import { errorMessage } from "@/lib/api/errors";
import type { DonorBloodType, RegisterInput } from "@/lib/api/types";
import { useAuth } from "@/lib/auth";
import { displayBloodType } from "@/lib/format";
import { t } from "@/lib/i18n/id";

const TYPES: DonorBloodType[] = ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-", "unknown"];

type Form = Omit<RegisterInput, "region" | "sex"> & { region: number | null; sex: "M" | "F" | "" };
type Errors = Partial<Record<keyof Form, string>>;

// Which step holds each field, so server errors can send the user back to it.
const FIELD_STEP: Record<keyof Form, number> = {
  email: 0,
  password: 0,
  full_name: 1,
  birth_date: 1,
  sex: 1,
  weight_kg: 1,
  phone: 1,
  blood_type: 2,
  region: 3,
  consent_notifications: 4,
};

function validate(step: number, f: Form): Errors {
  const e: Errors = {};
  const req = t.auth.required;
  if (step === 0) {
    if (!/^\S+@\S+\.\S+$/.test(f.email)) e.email = req;
    if (f.password.length < 8) e.password = t.auth.passwordHelp;
  }
  if (step === 1) {
    if (!f.full_name.trim()) e.full_name = req;
    if (!f.birth_date) e.birth_date = req;
    if (!f.sex) e.sex = req;
    if (!f.weight_kg) e.weight_kg = req;
  }
  if (step === 3 && !f.region) e.region = req;
  return e;
}

export default function RegisterPage() {
  const router = useRouter();
  const { login } = useAuth();
  const [step, setStep] = useState(0);
  const [form, setForm] = useState<Form>({
    email: "",
    password: "",
    full_name: "",
    birth_date: "",
    sex: "",
    blood_type: "unknown",
    weight_kg: "",
    region: null,
    phone: "",
    consent_notifications: false,
  });
  const [errors, setErrors] = useState<Errors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const headingRef = useRef<HTMLHeadingElement>(null);
  const total = t.auth.steps.length;

  const set = <K extends keyof Form>(key: K, value: Form[K]) => setForm((f) => ({ ...f, [key]: value }));

  function goTo(n: number) {
    setStep(n);
    requestAnimationFrame(() => headingRef.current?.focus());
  }

  async function next(e: React.FormEvent) {
    e.preventDefault();
    const errs = validate(step, form);
    setErrors(errs);
    if (Object.keys(errs).length) return;
    if (step < total - 1) return goTo(step + 1);

    setSubmitting(true);
    setFormError(null);
    try {
      await authApi.register({ ...form, region: form.region!, sex: form.sex as "M" | "F", email: form.email.trim() });
      await login(form.email.trim(), form.password);
      router.push("/dasbor");
    } catch (err) {
      setSubmitting(false);
      if (err instanceof ApiError && err.code === "validation_error") {
        const fe = err.fieldErrors as Errors;
        setErrors(fe);
        const first = Object.keys(fe)[0] as keyof Form | undefined;
        if (first && first in FIELD_STEP) goTo(FIELD_STEP[first]);
        else setFormError(Object.values(fe)[0] ?? errorMessage(err));
      } else {
        setFormError(errorMessage(err));
      }
    }
  }

  return (
    <div className="mx-auto max-w-lg px-4 pb-16 pt-10 sm:px-6">
      <h1 className="text-[2rem] leading-tight font-extrabold tracking-tight">{t.auth.registerTitle}</h1>
      <p className="mt-2 text-muted">{t.auth.registerIntro}</p>

      <ol className="mt-8 flex gap-1.5" aria-label={t.auth.stepOf(step + 1, total)}>
        {t.auth.steps.map((label, i) => (
          <li key={label} className="flex-1">
            <span className={`block h-1.5 rounded-full ${i <= step ? "bg-brand" : "bg-line"}`} />
            <span className={`mt-1.5 hidden text-sm font-semibold sm:block ${i === step ? "text-ink" : "text-muted"}`}>
              {label}
            </span>
          </li>
        ))}
      </ol>

      <form onSubmit={next} noValidate className="mt-8">
        <h2 ref={headingRef} tabIndex={-1} className="text-xl font-extrabold tracking-tight">
          <span className="block text-[0.95rem] font-semibold text-muted">{t.auth.stepOf(step + 1, total)}</span>
          {t.auth.steps[step]}
        </h2>

        <div className="mt-5 flex flex-col gap-5">
          {step === 0 && (
            <>
              <Field label={t.auth.email} help={t.auth.emailHelp} error={errors.email}>
                {(p) => (
                  <input
                    {...p}
                    type="email"
                    autoComplete="email"
                    value={form.email}
                    onChange={(e) => set("email", e.target.value)}
                    className={inputClass}
                  />
                )}
              </Field>
              <Field label={t.auth.password} help={t.auth.passwordHelp} error={errors.password}>
                {(p) => (
                  <input
                    {...p}
                    type="password"
                    autoComplete="new-password"
                    value={form.password}
                    onChange={(e) => set("password", e.target.value)}
                    className={inputClass}
                  />
                )}
              </Field>
            </>
          )}

          {step === 1 && (
            <>
              <Field label={t.auth.fullName} help={t.auth.fullNameHelp} error={errors.full_name}>
                {(p) => (
                  <input
                    {...p}
                    autoComplete="name"
                    value={form.full_name}
                    onChange={(e) => set("full_name", e.target.value)}
                    className={inputClass}
                  />
                )}
              </Field>
              <Field label={t.auth.birthDate} help={t.auth.birthDateHelp} error={errors.birth_date}>
                {(p) => (
                  <input
                    {...p}
                    type="date"
                    autoComplete="bday"
                    value={form.birth_date}
                    onChange={(e) => set("birth_date", e.target.value)}
                    className={inputClass}
                  />
                )}
              </Field>
              <fieldset aria-describedby="sex-help">
                <legend className="font-semibold">{t.auth.sex}</legend>
                <div className="mt-1.5 flex gap-2">
                  {(["M", "F"] as const).map((s) => (
                    <label
                      key={s}
                      className="inline-flex min-h-12 flex-1 cursor-pointer items-center justify-center rounded-[var(--radius-field)] border border-line-strong bg-surface px-3 font-semibold has-[:checked]:border-brand has-[:checked]:bg-brand-soft has-[:focus-visible]:outline-3 has-[:focus-visible]:outline-brand"
                    >
                      <input
                        type="radio"
                        name="sex"
                        className="sr-only"
                        checked={form.sex === s}
                        onChange={() => set("sex", s)}
                      />
                      {s === "M" ? t.auth.male : t.auth.female}
                    </label>
                  ))}
                </div>
                <p id="sex-help" className="mt-1.5 text-[0.9rem] text-muted">
                  {t.auth.sexHelp}
                </p>
                {errors.sex && <p className="text-[0.95rem] font-semibold text-critical">{errors.sex}</p>}
              </fieldset>
              <Field label={t.auth.weight} help={t.auth.weightHelp} error={errors.weight_kg}>
                {(p) => (
                  <input
                    {...p}
                    type="number"
                    inputMode="decimal"
                    min={20}
                    max={300}
                    step="0.1"
                    value={form.weight_kg}
                    onChange={(e) => set("weight_kg", e.target.value)}
                    className={`${inputClass} tabular`}
                  />
                )}
              </Field>
              <Field label={t.auth.phone} help={t.auth.phoneHelp} error={errors.phone}>
                {(p) => (
                  <input
                    {...p}
                    type="tel"
                    inputMode="tel"
                    autoComplete="tel"
                    value={form.phone}
                    onChange={(e) => set("phone", e.target.value)}
                    className={`${inputClass} tabular`}
                  />
                )}
              </Field>
            </>
          )}

          {step === 2 && (
            <fieldset aria-describedby="bt-help">
              <legend className="font-semibold">{t.auth.bloodType}</legend>
              <div className="mt-2 grid grid-cols-4 gap-2">
                {TYPES.map((bt) => (
                  <label
                    key={bt}
                    className={`inline-flex min-h-14 cursor-pointer items-center justify-center rounded-2xl border-2 border-line bg-surface font-extrabold has-[:checked]:border-brand has-[:checked]:bg-brand-soft has-[:focus-visible]:outline-3 has-[:focus-visible]:outline-brand ${
                      bt === "unknown" ? "col-span-4 text-base" : "tabular text-xl"
                    }`}
                  >
                    <input
                      type="radio"
                      name="blood_type"
                      className="sr-only"
                      checked={form.blood_type === bt}
                      onChange={() => set("blood_type", bt)}
                    />
                    {bt === "unknown" ? t.auth.unknownType : displayBloodType(bt)}
                  </label>
                ))}
              </div>
              <p id="bt-help" className="mt-2 text-[0.9rem] text-muted">
                {form.blood_type === "unknown" ? t.auth.unknownTypeHelp : t.auth.bloodTypeHelp}
              </p>
            </fieldset>
          )}

          {/* Kept mounted so the city/kecamatan picks survive going back and forth. */}
          <div hidden={step !== 3}>
            <RegionSelect value={form.region} onChange={(v) => set("region", v)} error={errors.region} />
          </div>

          {step === 4 && (
            <div>
              <label className="flex cursor-pointer items-start gap-3 rounded-[var(--radius-field)] border border-line-strong bg-surface p-4">
                <input
                  type="checkbox"
                  checked={form.consent_notifications}
                  onChange={(e) => set("consent_notifications", e.target.checked)}
                  aria-describedby="consent-help"
                  className="mt-0.5 h-6 w-6 shrink-0 accent-brand"
                />
                <span className="font-semibold">{t.auth.consent}</span>
              </label>
              <p id="consent-help" className="mt-2 text-[0.9rem] text-muted">
                {t.auth.consentHelp}
              </p>
            </div>
          )}
        </div>

        {formError && (
          <p role="alert" className="mt-5 font-semibold text-critical">
            {formError}
          </p>
        )}

        <div className="mt-8 flex gap-3">
          {step > 0 && (
            <SecondaryButton type="button" onClick={() => goTo(step - 1)}>
              {t.common.back}
            </SecondaryButton>
          )}
          <PrimaryButton type="submit" disabled={submitting} className="flex-1 sm:flex-none">
            {step < total - 1 ? t.common.next : submitting ? t.auth.registering : t.auth.submitRegister}
          </PrimaryButton>
        </div>
      </form>

      <p className="mt-8">
        {t.auth.haveAccount}{" "}
        <Link href="/masuk" className="font-bold text-brand underline underline-offset-4">
          {t.nav.login}
        </Link>
      </p>
    </div>
  );
}
