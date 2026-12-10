/**
 * Raw client tokens issued or rotated in this browser tab, so the client page's Playground
 * button can fill one in. OBLIX keeps only a hash, so a token issued anywhere else can never be
 * filled in. Kept in sessionStorage: gone when the tab closes, and cleared on sign-in and sign-out.
 */
import type { TokenCreated } from "@/types/governance";

const STORAGE_KEY = "oblix-issued-tokens";

export type IssuedToken = {
  id: number;
  clientId: number;
  clientCode: string;
  name: string;
  environment: string;
  expiresAt: string | null;
  raw: string;
};

function read(): IssuedToken[] {
  try {
    const value: unknown = JSON.parse(sessionStorage.getItem(STORAGE_KEY) ?? "[]");
    return Array.isArray(value) ? (value as IssuedToken[]) : [];
  } catch {
    return [];
  }
}

function write(list: IssuedToken[]): void {
  try {
    if (list.length) sessionStorage.setItem(STORAGE_KEY, JSON.stringify(list));
    else sessionStorage.removeItem(STORAGE_KEY);
  } catch {
    // Storage blocked (private mode, policy): the Playground button then opens without a token.
  }
}

/** Keeps a token just issued or rotated; a rotated token replaces the one it came from. */
export function rememberIssuedToken({ token, raw_token }: TokenCreated): void {
  const list = read().filter((t) => t.id !== token.id && t.id !== token.rotated_from_id);
  list.push({
    id: token.id,
    clientId: token.client_id,
    clientCode: token.client_code,
    name: token.token_name,
    environment: token.environment,
    expiresAt: token.expires_at,
    raw: raw_token,
  });
  write(list);
}

/** Drops a revoked token. */
export function forgetIssuedToken(id: number): void {
  write(read().filter((t) => t.id !== id));
}

/** Drops every token: on sign-in and sign-out, so the next administrator in this tab gets none. */
export function forgetIssuedTokens(): void {
  write([]);
}

/** The newest token issued in this tab for the client that has not expired, if any. */
export function issuedTokenFor(clientId: number): IssuedToken | null {
  const now = Date.now();
  return read()
    .filter((t) => t.clientId === clientId && (!t.expiresAt || Date.parse(t.expiresAt) > now))
    .at(-1) ?? null;
}
