import { useId } from "react";

export const inputClass =
  "min-h-12 w-full rounded-[var(--radius-field)] border border-line-strong bg-surface px-3 text-base aria-[invalid=true]:border-critical";

interface FieldProps {
  label: string;
  help?: string;
  error?: string;
  children: (props: { id: string; "aria-describedby"?: string; "aria-invalid"?: boolean }) => React.ReactNode;
}

/** A labelled form field with a one-line explanation and an inline error. */
export function Field({ label, help, error, children }: FieldProps) {
  const id = useId();
  const describedBy = [help && `${id}-help`, error && `${id}-err`].filter(Boolean).join(" ") || undefined;
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="font-semibold">
        {label}
      </label>
      {children({ id, "aria-describedby": describedBy, "aria-invalid": error ? true : undefined })}
      {help && (
        <p id={`${id}-help`} className="text-[0.9rem] text-muted">
          {help}
        </p>
      )}
      {error && (
        <p id={`${id}-err`} className="text-[0.95rem] font-semibold text-critical">
          {error}
        </p>
      )}
    </div>
  );
}

export function PrimaryButton({
  children,
  className = "",
  ...rest
}: React.ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button
      {...rest}
      className={`inline-flex min-h-12 items-center justify-center rounded-full bg-brand px-6 font-bold text-white hover:bg-brand-strong disabled:cursor-not-allowed disabled:opacity-60 ${className}`}
    >
      {children}
    </button>
  );
}

export function SecondaryButton({
  children,
  className = "",
  ...rest
}: React.ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button
      {...rest}
      className={`inline-flex min-h-12 items-center justify-center rounded-full border border-line-strong bg-surface px-5 font-semibold hover:bg-sunk disabled:opacity-60 ${className}`}
    >
      {children}
    </button>
  );
}
