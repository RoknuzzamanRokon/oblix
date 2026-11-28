"use client";

import { AlertCircle, CheckCircle2, Plus } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";

import { Card } from "@/components/Card";
import { PageHeader } from "@/components/PageHeader";
import { Badge, Dot, EnvBadge, Status } from "@/components/StatusPill";
import { PageFrame } from "@/components/shell/PageFrame";
import { Button } from "@/components/ui/Button";
import { EmptyState, ErrorBanner, Loading } from "@/components/ui/Feedback";
import { FilterSelect } from "@/components/ui/FilterSelect";
import { Pagination } from "@/components/ui/Pagination";
import { SearchInput } from "@/components/ui/SearchInput";
import { Table, Td, Th, Tr, TwoLine } from "@/components/ui/Table";
import { useAuth } from "@/features/auth/AuthProvider";
import { CreateConnectionModal } from "@/features/connections/CreateConnectionModal";
import { formatRelative } from "@/lib/format";
import { buildQuery, useApi, useDebounced } from "@/lib/hooks/useApi";
import type { Paginated } from "@/types/api";
import type { ProfileListItem } from "@/types/connections";
import type { Client, Supplier } from "@/types/registry";

export function Readiness({ item }: { item: ProfileListItem }) {
  if (item.readiness.ready) {
    return (
      <span className="inline-flex items-center gap-1.5 text-ink-soft">
        <CheckCircle2 size={14} strokeWidth={2.2} className="text-ok" aria-hidden />
        Ready
      </span>
    );
  }
  const hard = item.readiness.label === "No adapter";
  return (
    <span className={`inline-flex items-center gap-1.5 ${hard ? "text-err-text" : "text-warn"}`}>
      <AlertCircle size={14} strokeWidth={2.2} aria-hidden />
      {item.readiness.label}
    </span>
  );
}

export function LastTest({ item }: { item: ProfileListItem }) {
  if (!item.last_test) return <span className="text-ink-faint">Never tested</span>;
  const ok = item.last_test.status === "success";
  return (
    <span className="inline-flex items-center gap-2 text-ink-subtle" title={item.last_test.error_code ?? undefined}>
      <Dot tone={ok ? "ok" : "error"} />
      {formatRelative(item.last_test.tested_at)}
    </span>
  );
}

export function ConnectionTable({ items, showClient = true }: { items: ProfileListItem[]; showClient?: boolean }) {
  return (
    <Table
      head={
        <tr>
          <Th>Profile</Th>
          {showClient ? <Th>Client</Th> : null}
          <Th>Supplier</Th>
          <Th>Env</Th>
          <Th>Status</Th>
          <Th>Readiness</Th>
          <Th>Last test</Th>
          <Th className="text-right">Priority</Th>
        </tr>
      }
    >
      {items.map((p) => (
        <Tr key={p.id}>
          <Td>
            <Link href={`/connections/${p.id}`} className="group block">
              <TwoLine
                mono
                primary={<span className="group-hover:underline">{p.profile_code}</span>}
                secondary={
                  <span className="inline-flex items-center gap-1.5">
                    {p.profile_name}
                    {p.is_default ? <Badge tone="accent">default</Badge> : null}
                  </span>
                }
              />
            </Link>
          </Td>
          {showClient ? (
            <Td>
              <Link href={`/clients/${p.client_id}`} className="font-mono text-ink-muted hover:underline">
                {p.client_code}
              </Link>
            </Td>
          ) : null}
          <Td className="font-mono text-ink-muted">{p.supplier_slug}</Td>
          <Td>
            <EnvBadge env={p.environment} />
          </Td>
          <Td>
            <Status value={p.status} />
          </Td>
          <Td>
            <Readiness item={p} />
          </Td>
          <Td>
            <LastTest item={p} />
          </Td>
          <Td className="text-right font-mono text-ink-subtle">{p.priority}</Td>
        </Tr>
      ))}
    </Table>
  );
}

export function ConnectionsScreen() {
  const { can } = useAuth();
  const router = useRouter();
  const params = useSearchParams();
  const [search, setSearch] = useState("");
  const [client, setClient] = useState("");
  const [supplier, setSupplier] = useState("");
  const [environment, setEnvironment] = useState("");
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);
  const creating = params.get("new") === "1" && can("profiles.write");
  const term = useDebounced(search);

  const clients = useApi<Paginated<Client>>("/api/v1/admin/clients?page_size=100");
  const suppliers = useApi<Paginated<Supplier>>("/api/v1/admin/suppliers?page_size=100");
  const { data, error, loading } = useApi<Paginated<ProfileListItem>>(
    `/api/v1/admin/profiles${buildQuery({ search: term, client_id: client, supplier_id: supplier, environment, status, page, page_size: 25 })}`,
  );
  const filtered = Boolean(term || client || supplier || environment || status);
  const set = (fn: (v: string) => void) => (v: string) => {
    fn(v);
    setPage(1);
  };

  return (
    <PageFrame
      wide
      crumbs={[{ label: "Connections" }]}
      actions={
        can("profiles.write") ? (
          <Button variant="primary" icon={Plus} onClick={() => router.push("/connections?new=1")}>
            New connection
          </Button>
        ) : null
      }
    >
      <PageHeader
        title="Connections"
        description={data ? `${data.total} profile${data.total === 1 ? "" : "s"}${filtered ? " match the filters" : ""}` : undefined}
      />
      <div className="flex flex-wrap items-center gap-2">
        <SearchInput aria-label="Search connections" placeholder="Search profile code or name" value={search} onChange={(e) => set(setSearch)(e.target.value)} />
        <FilterSelect label="Client" value={client} onChange={set(setClient)} options={(clients.data?.items ?? []).map((c) => ({ value: String(c.id), label: c.client_code }))} />
        <FilterSelect label="Supplier" value={supplier} onChange={set(setSupplier)} options={(suppliers.data?.items ?? []).map((s) => ({ value: String(s.id), label: s.supplier_code }))} />
        <FilterSelect label="Environment" value={environment} onChange={set(setEnvironment)} options={[{ value: "production", label: "Production" }, { value: "sandbox", label: "Sandbox" }]} />
        <FilterSelect
          label="Status"
          value={status}
          onChange={set(setStatus)}
          options={[{ value: "active", label: "Active" }, { value: "testing", label: "Testing" }, { value: "disabled", label: "Disabled" }]}
        />
      </div>
      <ErrorBanner message={error} />
      <Card title="All connections" meta="A connection links one client to one supplier in one environment, with its own credentials." flush>
        {loading && !data ? <Loading rows={6} /> : null}
        {data && data.items.length === 0 ? (
          <EmptyState title={filtered ? "No connections match" : "No connections yet"}>
            {filtered ? "Clear a filter or search for another code." : "Create a connection to give a client access to a supplier."}
          </EmptyState>
        ) : null}
        {data && data.items.length > 0 ? (
          <>
            <ConnectionTable items={data.items} />
            <Pagination page={data.page} pageSize={data.page_size} total={data.total} onPage={setPage} />
          </>
        ) : null}
      </Card>
      <CreateConnectionModal open={creating} onClose={() => router.replace("/connections")} />
    </PageFrame>
  );
}
