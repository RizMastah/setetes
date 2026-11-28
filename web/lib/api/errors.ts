import { t } from "@/lib/i18n/id";

import { ApiError, NetworkError } from "./client";

/** A user-facing message for any error thrown by the API client. */
export function errorMessage(err: unknown): string {
  if (err instanceof NetworkError) return t.common.networkError;
  if (err instanceof ApiError) return t.bookingErrors[err.code] ?? err.message;
  return t.common.genericError;
}

export type Settled<T> = { ok: true; data: T } | { ok: false; error: unknown };

/** Await a request without throwing, so the caller can render either branch. */
export async function settle<T>(promise: Promise<T>): Promise<Settled<T>> {
  try {
    return { ok: true, data: await promise };
  } catch (error) {
    return { ok: false, error };
  }
}
