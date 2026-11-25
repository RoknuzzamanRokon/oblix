"use client";

import Link from "next/link";
import { useState } from "react";

import { Status } from "@/components/StatusPill";
import { Button } from "@/components/ui/Button";
import { EmptyState, ErrorBanner, Loading } from "@/components/ui/Feedback";
import { Select } from "@/components/ui/Field";
import { Pagination } from "@/components/ui/Pagination";
import { Table, Td, Th } from "@/components/ui/Table";
import { useAuth } from "@/features/auth/AuthProvider";
import { CreateTokenModal } from "@/features/tokens/CreateTokenModal";
import { RawTokenModal } from "@/features/tokens/RawTokenModal";
import { apiFetch, errorMessage } from "@/lib/api";
import { formatDateTime } from "@/lib/format";
import { buildQuery, useApi } from "@/lib/hooks/useApi";
import type { Paginated } from "@/types/api";
import type { Token, TokenCreated } from "@/types/governance";

export function TokenList({ clientId }: { clientId?: number }) {
  const { can } = useAuth();
  const editable = can("tokens.write");
  const [environment, setEnvironment] = useState("");
  const [activeOnly, setActiveOnly] = useState(true);
  const [page, setPage] = useState(1);
  const [creating, setCreating] = useState(false);
  const [created, setCreated] = useState<TokenCreated | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const path = clientId
    ? `/api/v1/admin/clients/${clientId}/tokens${buildQuery({ active_only: String(activeOnly), page, page_size: 25 })}`
    : `/api/v1/admin/tokens${buildQuery({ environment, active_only: String(activeOnly), page, page_size: 25 })}`;
  const { data, error, loading, reload } = useApi<Paginated<Token>>(path);

  async function revoke(token: Token) {
    if (!window.confirm(`Revoke ${token.display_prefix}…? Applications using it will stop working immediately.`)) return;
    setActionError(null);
    try {
      await apiFetch(`/api/v1/admin/tokens/${token.id}/revoke`, { method: "POST" });
      reload();
    } catch (err) {
      setActionError(errorMessage(err));
    }
  }

  async function rotate(token: Token) {
    if (!window.confirm(`Rotate ${token.display_prefix}…? The old token is revoked immediately and a new one is shown once.`)) return;
    setActionError(null);
    try {
      setCreated(await apiFetch<TokenCreated>(`/api/v1/admin/tokens/${token.id}/rotate`, { method: "POST" }));
      reload();
    } catch (err) {
      setActionError(errorMessage(err));
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        {clientId ? null : (
          <Select aria-label="Environment" value={environment} onChange={(e) => { setEnvironment(e.target.value); setPage(1); }} className="w-40">
            <option value="">Any env</option>
            <option value="sandbox">Sandbox</option>
            <option value="production">Production</option>
          </Select>
        )}
        <label className="flex items-center gap-2 text-sm text-slate-600">
          <input type="checkbox" className="size-4 accent-core-600" checked={activeOnly} onChange={(e) => { setActiveOnly(e.target.checked); setPage(1); }} />
          Active only
        </label>
        <div className="flex-1" />
        {editable ? <Button onClick={() => setCreating(true)}>New token</Button> : null}
      </div>

      <ErrorBanner message={error ?? actionError} />
      {loading && !data ? <Loading /> : null}
      {data && data.items.length === 0 ? <EmptyState title="No tokens">Issue a token for each consuming application.</EmptyState> : null}
      {data && data.items.length > 0 ? (
        <>
          <Table
            head={
              <tr>
                <Th>Token</Th>
                {clientId ? null : <Th>Client</Th>}
                <Th>Env</Th>
                <Th>Scopes</Th>
                <Th>Status</Th>
                <Th>Last used</Th>
                <Th>Expires</Th>
                <Th />
              </tr>
            }
          >
            {data.items.map((t) => (
              <tr key={t.id}>
                <Td>
                  <p className="font-medium text-slate-800">{t.token_name}</p>
                  <p className="font-mono text-xs text-slate-500">{t.display_prefix}_…</p>
                </Td>
                {clientId ? null : (
                  <Td>
                    <Link href={`/clients/${t.client_id}`} className="font-mono text-xs hover:underline">
                      {t.client_code}
                    </Link>
                  </Td>
                )}
                <Td className="text-xs">{t.environment}</Td>
                <Td className="max-w-48 text-[11px] font-mono text-slate-500">{t.scopes.join(" ")}</Td>
                <Td>
                  <Status value={t.status} />
                </Td>
                <Td className="text-xs text-slate-500">{formatDateTime(t.last_used_at)}</Td>
                <Td className="text-xs text-slate-500">{t.expires_at ? formatDateTime(t.expires_at) : "never"}</Td>
                <Td className="whitespace-nowrap text-right">
                  {editable && t.status !== "revoked" ? (
                    <>
                      <Button variant="ghost" onClick={() => void rotate(t)}>
                        Rotate
                      </Button>
                      <Button variant="ghost" className="text-rose-600" onClick={() => void revoke(t)}>
                        Revoke
                      </Button>
                    </>
                  ) : null}
                </Td>
              </tr>
            ))}
          </Table>
          <Pagination page={data.page} pageSize={data.page_size} total={data.total} onPage={setPage} />
        </>
      ) : null}

      <CreateTokenModal
        open={creating}
        fixedClientId={clientId}
        onClose={() => setCreating(false)}
        onCreated={(c) => {
          setCreating(false);
          setCreated(c);
          reload();
        }}
      />
      <RawTokenModal created={created} onClose={() => setCreated(null)} />
    </div>
  );
}
