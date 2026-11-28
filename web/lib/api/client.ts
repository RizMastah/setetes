import type { ApiErrorBody, TokenPair } from "./types";

export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/v1").replace(/\/$/, "");

/** An error returned by the API in its `{ error: { code, message, details } }` shape. */
export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
    public details: Record<string, unknown> = {},
  ) {
    super(message);
    this.name = "ApiError";
  }

  /** Field errors from a validation_error response, as { field: "first message" }. */
  get fieldErrors(): Record<string, string> {
    if (this.code !== "validation_error") return {};
    const out: Record<string, string> = {};
    for (const [field, value] of Object.entries(this.details)) {
      out[field] = Array.isArray(value) ? String(value[0]) : String(value);
    }
    return out;
  }
}

export class NetworkError extends Error {
  constructor() {
    super("network");
    this.name = "NetworkError";
  }
}

type Query = Record<string, string | number | boolean | undefined | null>;

export function buildUrl(path: string, query?: Query): string {
  const url = new URL(`${API_URL}${path}`);
  for (const [key, value] of Object.entries(query ?? {})) {
    if (value !== undefined && value !== null && value !== "") url.searchParams.set(key, String(value));
  }
  return url.toString();
}

async function parse<T>(res: Response): Promise<T> {
  if (res.status === 204) return undefined as T;
  const body = await res.json().catch(() => null);
  if (!res.ok) {
    const err = (body as ApiErrorBody | null)?.error;
    throw new ApiError(res.status, err?.code ?? "error", err?.message ?? res.statusText, err?.details ?? {});
  }
  return body as T;
}

/** Unauthenticated request, usable from Server and Client Components. */
export async function request<T>(path: string, init: RequestInit & { query?: Query } = {}): Promise<T> {
  const { query, ...rest } = init;
  let res: Response;
  try {
    res = await fetch(buildUrl(path, query), {
      ...rest,
      headers: { Accept: "application/json", "Content-Type": "application/json", ...rest.headers },
    });
  } catch {
    throw new NetworkError();
  }
  return parse<T>(res);
}

// --- Token storage (browser only) -------------------------------------------

const ACCESS_KEY = "setetes.access";
const REFRESH_KEY = "setetes.refresh";

function storage(): Storage | null {
  try {
    return typeof window === "undefined" ? null : window.localStorage;
  } catch {
    return null;
  }
}

export const tokens = {
  get access() {
    return storage()?.getItem(ACCESS_KEY) ?? null;
  },
  get refresh() {
    return storage()?.getItem(REFRESH_KEY) ?? null;
  },
  set(pair: Partial<TokenPair>) {
    if (pair.access) storage()?.setItem(ACCESS_KEY, pair.access);
    if (pair.refresh) storage()?.setItem(REFRESH_KEY, pair.refresh);
  },
  clear() {
    storage()?.removeItem(ACCESS_KEY);
    storage()?.removeItem(REFRESH_KEY);
  },
};

let refreshing: Promise<boolean> | null = null;

async function refreshAccess(): Promise<boolean> {
  const refresh = tokens.refresh;
  if (!refresh) return false;
  refreshing ??= request<TokenPair>("/auth/token/refresh/", { method: "POST", body: JSON.stringify({ refresh }) })
    .then((pair) => {
      tokens.set(pair);
      return true;
    })
    .catch(() => {
      tokens.clear();
      return false;
    })
    .finally(() => {
      refreshing = null;
    });
  return refreshing;
}

/** Authenticated request from the browser. Refreshes the access token once on 401. */
export async function authRequest<T>(path: string, init: RequestInit & { query?: Query } = {}): Promise<T> {
  const attempt = () =>
    request<T>(path, {
      ...init,
      headers: { ...(tokens.access ? { Authorization: `Bearer ${tokens.access}` } : {}), ...init.headers },
    });
  try {
    return await attempt();
  } catch (err) {
    if (err instanceof ApiError && err.status === 401 && (await refreshAccess())) return attempt();
    throw err;
  }
}
