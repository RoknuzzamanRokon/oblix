"use client";

import { Plus } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";

import { Card } from "@/components/Card";
import { PageHeader } from "@/components/PageHeader";
import { Status } from "@/components/StatusPill";
import { PageFrame } from "@/components/shell/PageFrame";
import { Button } from "@/components/ui/Button";
import { EmptyState, ErrorBanner, Loading } from "@/components/ui/Feedback";
import { Pagination } from "@/components/ui/Pagination";
import { SearchInput } from "@/components/ui/SearchInput";
import { Segmented } from "@/components/ui/Segmented";
import { Table, Td, Th, Tr, TwoLine } from "@/components/ui/Table";
import { useAuth } from "@/features/auth/AuthProvider";
import { CreateClientModal } from "@/features/clients/CreateClientModal";
import { formatRelative } from "@/lib/format";
import { buildQuery, useApi, useDebounced } from "@/lib/hooks/useApi";
import type { Paginated } from "@/types/api";
import type { DashboardSummary } from "@/types/governance";
import type { ClientListItem } from "@/types/registry";

type StatusFilter = "" | "active" | "suspended" | "disabled";

export function ClientsScreen() {
  const { can } = useAuth();
  const router = useRouter();
  const params = useSearchParams();
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState<StatusFilter>("");
  const [page, setPage] = useState(1);
  const creating = params.get("new") === "1" && can("clients.write");
  const term = useDebounced(search);

  const summary = useApi<DashboardSummary>(can("dashboard.read") ? "/api/v1/admin/dashboard" : null);
  const { data, error, loading } = useApi<Paginated<ClientListItem>>(
    `/api/v1/admin/clients${buildQuery({ search: term, status, page, page_size: 25 })}`,
  );
  const counts = summary.data?.clients;
  const filtered = Boolean(term || status);

  return (
    <PageFrame
      wide
      crumbs={[{ label: "Clients" }]}
      actions={
        can("clients.write") ? (
          <Button variant="primary" icon={Plus} onClick={() => router.push("/clients?new=1")}>
            New client
          </Button>
        ) : null
      }
    >
      <PageHeader title="Clients" description="Each client gets its own supplier connections, credentials and API tokens. Nothing is shared between clients." />
      <div className="flex flex-wrap items-center gap-2">
        <Segmented<StatusFilter>
          label="Client status"
          value={status}
          onChange={(v) => {
            setStatus(v);
            setPage(1);
          }}
          options={[
            { value: "", label: "All", count: counts?.total },
            { value: "active", label: "Active", count: counts ? (counts.by_status.active ?? 0) : undefined },
            { value: "suspended", label: "Suspended", count: counts ? (counts.by_status.suspended ?? 0) : undefined },
            { value: "disabled", label: "Disabled", count: counts ? (counts.by_status.disabled ?? 0) : undefined },
          ]}
        />
        <SearchInput
          aria-label="Search clients"
          placeholder="Search code or name"
          value={search}
          onChange={(e) => {
            setSearch(e.target.value);
            setPage(1);
          }}
        />
      </div>
      <ErrorBanner message={error} />
      <Card flush>
        {loading && !data ? <Loading rows={6} /> : null}
        {data && data.items.length === 0 ? (
          <EmptyState title={filtered ? "No clients match" : "No clients yet"}>
            {filtered ? "Try another search or status." : "Create the first client, then give it a connection and a token."}
          </EmptyState>
        ) : null}
        {data && data.items.length > 0 ? (
          <>
            <Table
              head={
                <tr>
                  <Th>Client</Th>
                  <Th>Status</Th>
                  <Th>Connections</Th>
                  <Th>Active tokens</Th>
                  <Th>Last API use</Th>
                  <Th className="text-right">Updated</Th>
                </tr>
              }
            >
              {data.items.map((c) => (
                <Tr key={c.id}>
                  <Td>
                    <Link href={`/clients/${c.id}`} className="group block">
                      <TwoLine mono primary={<span className="group-hover:underline">{c.client_code}</span>} secondary={c.client_name} />
                    </Link>
                  </Td>
                  <Td>
                    <Status value={c.status} />
                  </Td>
                  <Td className="tabular text-ink-muted">
                    {c.usage.connection_count}
                    {c.usage.production_connection_count > 0 ? (
                      <span className="ml-1.5 text-xs text-prod-text">{c.usage.production_connection_count} prod</span>
                    ) : null}
                  </Td>
                  <Td className={c.usage.active_token_count ? "tabular text-ink-muted" : "text-ink-faint"}>
                    {c.usage.active_token_count || "None"}
                  </Td>
                  <Td className="text-ink-subtle">{c.usage.last_used_at ? formatRelative(c.usage.last_used_at) : <span className="text-ink-faint">Never</span>}</Td>
                  <Td className="text-right text-ink-subtle">{formatRelative(c.updated_at)}</Td>
                </Tr>
              ))}
            </Table>
            <Pagination page={data.page} pageSize={data.page_size} total={data.total} onPage={setPage} />
          </>
        ) : null}
      </Card>
      <CreateClientModal open={creating} onClose={() => router.replace("/clients")} onCreated={() => undefined} />
    </PageFrame>
  );
}
