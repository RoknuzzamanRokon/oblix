"use client";

import { KeyRound } from "lucide-react";
import { useState } from "react";

import { Card } from "@/components/Card";
import { PageHeader } from "@/components/PageHeader";
import { PageFrame } from "@/components/shell/PageFrame";
import { Button } from "@/components/ui/Button";
import { EmptyState, ErrorBanner, Loading } from "@/components/ui/Feedback";
import { FilterSelect } from "@/components/ui/FilterSelect";
import { Pagination } from "@/components/ui/Pagination";
import { SearchInput } from "@/components/ui/SearchInput";
import { Segmented } from "@/components/ui/Segmented";
import { useAuth } from "@/features/auth/AuthProvider";
import { NoAccess } from "@/features/auth/RequirePermission";
import { CreateTokenModal } from "@/features/tokens/CreateTokenModal";
import { RawTokenModal } from "@/features/tokens/RawTokenModal";
import { TokenTable, useTokenActions } from "@/features/tokens/TokenTable";
import { buildQuery, useApi, useDebounced } from "@/lib/hooks/useApi";
import type { Paginated } from "@/types/api";
import type { Token } from "@/types/governance";
import type { Client } from "@/types/registry";

type StatusFilter = "" | "active" | "expired" | "revoked";
const COUNT = "/api/v1/admin/tokens?page_size=1";

function useCount(path: string | null, version: number) {
  return useApi<Paginated<Token>>(path ? `${path}&v=${version}` : null).data?.total;
}

export function TokensScreen() {
  const { can } = useAuth();
  const allowed = can("tokens.read");
  const [status, setStatus] = useState<StatusFilter>("active");
  const [environment, setEnvironment] = useState("");
  const [client, setClient] = useState("");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [creating, setCreating] = useState(false);
  const [version, setVersion] = useState(0);
  const term = useDebounced(search);

  const clients = useApi<Paginated<Client>>(allowed ? "/api/v1/admin/clients?page_size=100" : null);
  const { data, error, loading, reload } = useApi<Paginated<Token>>(
    allowed
      ? `/api/v1/admin/tokens${buildQuery({ status, environment, client_id: client, search: term, page, page_size: 25, v: version })}`
      : null,
  );
  const bump = () => {
    setVersion((v) => v + 1);
    reload();
  };
  const actions = useTokenActions(bump);
  const counts = {
    all: useCount(allowed ? COUNT : null, version),
    active: useCount(allowed ? `${COUNT}&status=active` : null, version),
    expired: useCount(allowed ? `${COUNT}&status=expired` : null, version),
    revoked: useCount(allowed ? `${COUNT}&status=revoked` : null, version),
  };
  const [issued, setIssued] = useState<Parameters<typeof RawTokenModal>[0]["created"]>(null);
  const filtered = Boolean(environment || client || term);
  const reset = <T,>(fn: (v: T) => void) => (v: T) => {
    fn(v);
    setPage(1);
  };

  return (
    <PageFrame
      wide
      crumbs={[{ label: "Client tokens" }]}
      actions={
        can("tokens.write") ? (
          <Button variant="primary" icon={KeyRound} onClick={() => setCreating(true)}>
            Issue token
          </Button>
        ) : null
      }
    >
      <PageHeader
        title="Client tokens"
        description="Consuming applications authenticate with these. OBLIX keeps only an HMAC hash, so a token is shown once, when it is issued."
      />
      {!allowed ? (
        <NoAccess />
      ) : (
        <>
          <div className="flex flex-wrap items-center gap-2">
            <Segmented<StatusFilter>
              label="Token status"
              value={status}
              onChange={reset(setStatus)}
              options={[
                { value: "", label: "All", count: counts.all },
                { value: "active", label: "Active", count: counts.active },
                { value: "expired", label: "Expired", count: counts.expired },
                { value: "revoked", label: "Revoked", count: counts.revoked },
              ]}
            />
            <SearchInput aria-label="Search tokens" placeholder="Search name or prefix" value={search} onChange={(e) => reset(setSearch)(e.target.value)} />
            <FilterSelect
              label="Environment"
              value={environment}
              onChange={reset(setEnvironment)}
              options={[
                { value: "production", label: "Production" },
                { value: "sandbox", label: "Sandbox" },
              ]}
            />
            <FilterSelect
              label="Client"
              value={client}
              onChange={reset(setClient)}
              options={(clients.data?.items ?? []).map((c) => ({ value: String(c.id), label: c.client_code }))}
            />
          </div>
          <ErrorBanner message={error ?? actions.error} />
          <Card flush>
            {loading && !data ? <Loading rows={6} /> : null}
            {data && data.items.length === 0 ? (
              <EmptyState title={filtered || status ? "No tokens match" : "No tokens yet"}>
                {filtered || status ? "Try another status or filter." : "Issue one token per consuming application, so each can be revoked alone."}
              </EmptyState>
            ) : null}
            {data && data.items.length > 0 ? (
              <>
                <TokenTable items={data.items} editable={can("tokens.write")} onRotate={(t) => void actions.rotate(t)} onRevoke={(t) => void actions.revoke(t)} />
                <Pagination page={data.page} pageSize={data.page_size} total={data.total} onPage={setPage} />
              </>
            ) : null}
          </Card>
        </>
      )}
      <CreateTokenModal
        open={creating}
        onClose={() => setCreating(false)}
        onCreated={(c) => {
          setCreating(false);
          setIssued(c);
          bump();
        }}
      />
      <RawTokenModal created={issued ?? actions.created} onClose={() => (issued ? setIssued(null) : actions.setCreated(null))} />
    </PageFrame>
  );
}
