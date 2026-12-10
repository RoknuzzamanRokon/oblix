import type { ApiErrorBody } from "@/types/api";

export const CSRF_COOKIE = "oblix_csrf";
export const CSRF_HEADER = "X-CSRF-Token";
export const UNAUTHENTICATED_EVENT = "oblix:unauthenticated";

const UNSAFE_METHODS = new Set(["POST", "PUT", "PATCH", "DELETE"]);

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details?: unknown;
  readonly requestId: string | null;

  constructor(status: number, code: string, message: string, details?: unknown, requestId: string | null = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
    this.requestId = requestId;
  }
}

function isErrorBody(value: unknown): value is ApiErrorBody {
  return (
    typeof value === "object" &&
    value !== null &&
    "error" in value &&
    typeof (value as ApiErrorBody).error?.code === "string"
  );
}

export function readCookie(name: string): string | null {
  if (typeof document === "undefined") return null;
  const prefix = `${name}=`;
  for (const part of document.cookie.split(";")) {
    const item = part.trim();
    if (item.startsWith(prefix)) return decodeURIComponent(item.slice(prefix.length));
  }
  return null;
}

export type ApiRequestInit = Omit<RequestInit, "body"> & { json?: unknown; body?: BodyInit };

/**
 * Browser-side fetch for the OBLIX API. Always same-origin (`/api/...`), always sends the
 * session cookie, never caches, adds the CSRF header on unsafe methods.
 */
export async function apiFetch<T>(path: string, init: ApiRequestInit = {}): Promise<T> {
  const { json, ...rest } = init;
  const method = (rest.method ?? (json !== undefined ? "POST" : "GET")).toUpperCase();
  const headers = new Headers(rest.headers);
  headers.set("Accept", "application/json");

  let body = rest.body;
  if (json !== undefined) {
    headers.set("Content-Type", "application/json");
    body = JSON.stringify(json);
  }
  if (UNSAFE_METHODS.has(method)) {
    const csrf = readCookie(CSRF_COOKIE);
    if (csrf) headers.set(CSRF_HEADER, csrf);
  }

  let response: Response;
  try {
    response = await fetch(path, { ...rest, method, body, headers, credentials: "same-origin", cache: "no-store" });
  } catch {
    throw new ApiError(0, "NETWORK_ERROR", "Cannot reach the OBLIX API.");
  }

  if (response.status === 204) return undefined as T;

  const text = await response.text();
  let parsed: unknown = null;
  if (text) {
    try {
      parsed = JSON.parse(text);
    } catch {
      parsed = null;
    }
  }

  if (!response.ok) {
    const error = isErrorBody(parsed)
      ? new ApiError(response.status, parsed.error.code, parsed.error.message, parsed.error.details, parsed.request_id)
      : new ApiError(response.status, "HTTP_ERROR", `Request failed with status ${response.status}.`);
    if (error.code === "NOT_AUTHENTICATED" && typeof window !== "undefined") {
      window.dispatchEvent(new CustomEvent(UNAUTHENTICATED_EVENT));
    }
    throw error;
  }
  return parsed as T;
}

export function errorMessage(err: unknown, fallback = "Something went wrong."): string {
  return err instanceof ApiError ? err.message : fallback;
}
