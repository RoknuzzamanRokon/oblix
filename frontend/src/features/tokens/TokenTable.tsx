"use client";

import Link from "next/link";
import { useState } from "react";

import { Chips, EnvBadge, Status } from "@/components/StatusPill";
import { Button } from "@/components/ui/Button";
import { Table, Td, Th, Tr, TwoLine } from "@/components/ui/Table";
import { forgetIssuedToken, rememberIssuedToken } from "@/features/tokens/issuedTokens";
import { apiFetch, errorMessage } from "@/lib/api";
import { formatDate, formatRelative } from "@/lib/format";
import type { Token, TokenCreated } from "@/types/governance";

/** Revoke / rotate with confirmation. Rotation returns the new raw token once. */
export function useTokenActions(reload: () => void) {
  const [created, setCreated] = useState<TokenCreated | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function revoke(token: Token) {
    if (!window.confirm(`Revoke ${token.display_prefix}…? Applications using it stop working immediately.`)) return;
    setError(null);
    try {
      await apiFetch(`/api/v1/admin/tokens/${token.id}/revoke`, { method: "POST" });
      forgetIssuedToken(token.id);
      reload();
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  async function rotate(token: Token) {
    if (!window.confirm(`Rotate ${token.display_prefix}…? The old token is revoked now and the new one is shown once.`)) return;
    setError(null);
    try {
      const created = await apiFetch<TokenCreated>(`/api/v1/admin/tokens/${token.id}/rotate`, { method: "POST" });
      rememberIssuedToken(created);
      setCreated(created);
      reload();
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  return { created, setCreated, error, revoke, rotate };
}

function expiry(token: Token) {
  if (!token.expires_at) return <span className="text-ink-faint">Never</span>;
  const days = (new Date(token.expires_at).getTime() - Date.now()) / 86_400_000;
  const soon = token.status === "active" && days <= 30;
  return (
    <span className={soon ? "text-warn" : "text-ink-subtle"} title={formatDate(token.expires_at)}>
      {formatRelative(token.expires_at)}
    </span>
  );
}

export function TokenTable({
  items,
  showClient = true,
  editable,
  onRotate,
  onRevoke,
}: {
  items: Token[];
  showClient?: boolean;
  editable: boolean;
  onRotate: (t: Token) => void;
  onRevoke: (t: Token) => void;
}) {
  return (
    <Table
      head={
        <tr>
          <Th>Token</Th>
          {showClient ? <Th>Client</Th> : null}
          <Th>Env</Th>
          <Th>Scopes</Th>
          <Th>Status</Th>
          <Th>Last used</Th>
          <Th>Expires</Th>
          <Th />
        </tr>
      }
    >
      {items.map((t) => (
        <Tr key={t.id} className={t.status === "revoked" ? "opacity-60" : undefined}>
          <Td>
            <TwoLine primary={t.token_name} secondary={<span className="font-mono">{t.display_prefix}_…</span>} />
          </Td>
          {showClient ? (
            <Td>
              <Link href={`/clients/${t.client_id}`} className="font-mono text-ink-muted hover:underline">
                {t.client_code}
              </Link>
            </Td>
          ) : null}
          <Td>
            <EnvBadge env={t.environment} />
          </Td>
          <Td className="max-w-64">
            <Chips items={t.scopes} />
          </Td>
          <Td>
            <Status value={t.status} />
          </Td>
          <Td className="text-ink-subtle">{t.last_used_at ? formatRelative(t.last_used_at) : <span className="text-ink-faint">Never</span>}</Td>
          <Td>{expiry(t)}</Td>
          <Td className="text-right whitespace-nowrap">
            {editable && t.status !== "revoked" ? (
              <>
                <Button size="sm" variant="ghost" onClick={() => onRotate(t)}>
                  Rotate
                </Button>
                <Button size="sm" variant="ghost" className="text-err-text" onClick={() => onRevoke(t)}>
                  Revoke
                </Button>
              </>
            ) : null}
          </Td>
        </Tr>
      ))}
    </Table>
  );
}
