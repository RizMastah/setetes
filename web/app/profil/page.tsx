"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { Field, inputClass, PrimaryButton } from "@/components/Field";
import { RequireDonor } from "@/components/RequireDonor";
import { ApiError } from "@/lib/api/client";
import { donorApi } from "@/lib/api/donor";
import { errorMessage } from "@/lib/api/errors";
import type { DonorProfile } from "@/lib/api/types";
import { useAuth } from "@/lib/auth";
import { displayBloodType, formatDate } from "@/lib/format";
import { t } from "@/lib/i18n/id";

function ProfileForm({ profile }: { profile: DonorProfile }) {
  const { reload, logout } = useAuth();
  const router = useRouter();
  const [weight, setWeight] = useState(profile.weight_kg);
  const [phone, setPhone] = useState("");
  const [consent, setConsent] = useState(profile.consent_notifications);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [message, setMessage] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [deleting, setDeleting] = useState(false);

  async function save(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setErrors({});
    setMessage(null);
    try {
      await donorApi.updateProfile({
        weight_kg: weight,
        consent_notifications: consent,
        ...(phone ? { phone } : {}),
      });
      await reload();
      setPhone("");
      setMessage(t.common.saved);
    } catch (err) {
      if (err instanceof ApiError) setErrors(err.fieldErrors);
      setMessage(errorMessage(err));
    } finally {
      setSaving(false);
    }
  }

  async function remove() {
    if (!window.confirm(t.profile.deleteConfirm)) return;
    setDeleting(true);
    try {
      await donorApi.deleteAccount();
      await logout();
      router.push("/");
    } catch (err) {
      setMessage(errorMessage(err));
      setDeleting(false);
    }
  }

  const area = profile.region_detail.map((r) => r.name).join(", ");

  return (
    <div className="grid gap-10 lg:grid-cols-[1fr_1fr]">
      <div>
        <dl className="grid gap-4 rounded-[var(--radius-card)] border border-line bg-surface p-5 sm:grid-cols-2">
          <div>
            <dt className="text-[0.9rem] text-muted">{t.auth.fullName}</dt>
            <dd className="font-semibold">{profile.full_name}</dd>
          </div>
          <div>
            <dt className="text-[0.9rem] text-muted">{t.auth.email}</dt>
            <dd className="font-semibold break-all">{profile.email}</dd>
          </div>
          <div>
            <dt className="text-[0.9rem] text-muted">{t.auth.birthDate}</dt>
            <dd className="font-semibold">{formatDate(profile.birth_date)}</dd>
          </div>
          <div>
            <dt className="text-[0.9rem] text-muted">{t.auth.bloodType}</dt>
            <dd className="font-semibold tabular">
              {profile.blood_type === "unknown" ? t.auth.unknownType : displayBloodType(profile.blood_type)}
            </dd>
          </div>
          <div className="sm:col-span-2">
            <dt className="text-[0.9rem] text-muted">{t.auth.kelurahan}</dt>
            <dd className="font-semibold">{area}</dd>
          </div>
        </dl>

        <form onSubmit={save} className="mt-8 flex flex-col gap-5" noValidate>
          <Field label={t.auth.weight} help={t.auth.weightHelp} error={errors.weight_kg}>
            {(p) => (
              <input
                {...p}
                type="number"
                inputMode="decimal"
                step="0.1"
                value={weight}
                onChange={(e) => setWeight(e.target.value)}
                className={`${inputClass} tabular`}
              />
            )}
          </Field>
          <Field
            label={t.auth.phone}
            help={`${t.profile.phoneCurrent(profile.phone_masked)} ${t.auth.phoneHelp}`}
            error={errors.phone}
          >
            {(p) => (
              <input
                {...p}
                type="tel"
                inputMode="tel"
                autoComplete="tel"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                className={`${inputClass} tabular`}
              />
            )}
          </Field>
          <div>
            <label className="flex cursor-pointer items-start gap-3 rounded-[var(--radius-field)] border border-line-strong bg-surface p-4">
              <input
                type="checkbox"
                checked={consent}
                onChange={(e) => setConsent(e.target.checked)}
                aria-describedby="consent-help"
                className="mt-0.5 h-6 w-6 shrink-0 accent-brand"
              />
              <span className="font-semibold">{t.auth.consent}</span>
            </label>
            <p id="consent-help" className="mt-2 text-[0.9rem] text-muted">
              {t.auth.consentHelp}
            </p>
          </div>
          {message && (
            <p role="status" className="font-semibold">
              {message}
            </p>
          )}
          <PrimaryButton type="submit" disabled={saving} className="self-start">
            {saving ? t.common.loading : t.common.save}
          </PrimaryButton>
        </form>
      </div>

      <section aria-labelledby="hapus-akun" className="self-start rounded-[var(--radius-card)] border border-line p-5">
        <h2 id="hapus-akun" className="text-lg font-extrabold">
          {t.profile.deleteTitle}
        </h2>
        <p className="mt-1 text-muted">{t.profile.deleteBody}</p>
        <button
          type="button"
          onClick={remove}
          disabled={deleting}
          className="mt-4 inline-flex min-h-11 items-center rounded-full border-2 border-brand px-5 font-bold text-brand hover:bg-brand-soft disabled:opacity-60"
        >
          {deleting ? t.profile.deleting : t.profile.deleteButton}
        </button>
      </section>
    </div>
  );
}

export default function ProfilePage() {
  return (
    <div className="mx-auto max-w-6xl px-4 pb-16 pt-8 sm:px-6 md:pt-12">
      <h1 className="text-[2rem] leading-tight font-extrabold tracking-tight">{t.profile.title}</h1>
      <p className="mt-1 mb-8 text-muted">{t.profile.intro}</p>
      <RequireDonor path="/profil">{(me) => <ProfileForm profile={me.donor_profile} />}</RequireDonor>
    </div>
  );
}
