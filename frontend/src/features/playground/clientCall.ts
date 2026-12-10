import { CSRF_COOKIE, CSRF_HEADER, readCookie } from "@/lib/api";

/**
 * Calls the client API, either exactly as a client does with a pasted token (same-origin /api,
 * the bearer token, no admin session cookie; the token stays in the page, nothing stores it), or
 * as one of a client's tokens by id: the admin session goes with it and OBLIX sends the request as
 * that token, whose value it does not keep. The latter needs tokens.write and is audited.
 */

/** Must match ACT_AS_TOKEN_HEADER in the backend's app/api/deps.py. */
const ACT_AS_TOKEN_HEADER = "X-Oblix-Act-As-Token";

export type ClientAuth = { token: string } | { tokenId: number };

export type ClientReply = {
  status: number;
  ok: boolean;
  /** Time in the browser, from sending to the last byte. */
  ms: number;
  bytes: number;
  text: string;
  /** The parsed JSON, or undefined when the answer is not JSON (e.g. an nginx error page). */
  json: unknown;
  requestId: string | null;
};

export async function clientCall(
  path: string,
  auth: ClientAuth,
  init: { method?: "GET" | "POST"; body?: string; signal?: AbortSignal } = {},
): Promise<ClientReply> {
  const method = init.method ?? "GET";
  const headers = new Headers({ Accept: "application/json" });
  if ("token" in auth) {
    headers.set("Authorization", `Bearer ${auth.token}`);
  } else {
    headers.set(ACT_AS_TOKEN_HEADER, String(auth.tokenId));
    const csrf = method === "GET" ? null : readCookie(CSRF_COOKIE);
    if (csrf) headers.set(CSRF_HEADER, csrf);
  }
  if (init.body !== undefined) headers.set("Content-Type", "application/json");
  const started = performance.now();
  const response = await fetch(path, {
    method,
    headers,
    body: init.body,
    signal: init.signal,
    credentials: "token" in auth ? "omit" : "same-origin",
    cache: "no-store",
  });
  const buffer = await response.arrayBuffer();
  const ms = Math.round(performance.now() - started);
  const text = new TextDecoder().decode(buffer);
  let json: unknown = undefined;
  try {
    json = text ? JSON.parse(text) : undefined;
  } catch {
    json = undefined;
  }
  const bodyId = json && typeof json === "object" ? (json as { request_id?: unknown }).request_id : null;
  return {
    status: response.status,
    ok: response.ok,
    ms,
    bytes: buffer.byteLength,
    text,
    json,
    requestId: response.headers.get("x-request-id") ?? (typeof bodyId === "string" ? bodyId : null),
  };
}

/** The error envelope's parts, when the answer is one. */
export function errorOf(reply: ClientReply): { code: string; message: string; details: Record<string, unknown> } | null {
  const error = reply.json && typeof reply.json === "object" ? (reply.json as { error?: unknown }).error : null;
  if (!error || typeof error !== "object") return null;
  const { code, message, details } = error as { code?: unknown; message?: unknown; details?: unknown };
  return {
    code: typeof code === "string" ? code : "ERROR",
    message: typeof message === "string" ? message : "",
    details: details && typeof details === "object" && !Array.isArray(details) ? (details as Record<string, unknown>) : {},
  };
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(2)} MB`;
}
