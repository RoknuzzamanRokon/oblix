"use client";

import { AlertCircle, CheckCircle2, Plus } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";

import { Card } from "@/components/Card";
import { PageHeader } from "@/components/PageHeader";
import { Chips, Status } from "@/components/StatusPill";
import { PageFrame } from "@/components/shell/PageFrame";
import { Button } from "@/components/ui/Button";
import { EmptyState, ErrorBanner, Loading } from "@/components/ui/Feedback";
import { Pagination } from "@/components/ui/Pagination";
import { SearchInput } from "@/components/ui/SearchInput";
import { Segmented } from "@/components/ui/Segmented";
import { Table, Td, Th, Tr, TwoLine } from "@/components/ui/Table";
import { useAuth } from "@/features/auth/AuthProvider";
import { CreateSupplierModal } from "@/features/suppliers/CreateSupplierModal";
import { buildQuery, useApi, useDebounced } from "@/lib/hooks/useApi";
import type { Paginated } from "@/types/api";
import type { DashboardSummary } from "@/types/governance";
import type { SupplierListItem } from "@/types/registry";

type StatusFilter = "" | "active" | "disabled";

export function AdapterState({ installed, name }: { installed: boolean; name?: string | null }) {
  return installed ? (
    <span className="inline-flex items-center gap-1.5 text-ink-soft">
      <CheckCircle2 size={14} strokeWidth={2.2} className="text-ok" aria-hidden />
      {name ?? "Installed"}
    </span>
  ) : (
    <span className="inline-flex items-center gap-1.5 text-err-text">
      <AlertCircle size={14} strokeWidth={2.2} aria-hidden />
      Not installed
    </span>
  );
}

export function SuppliersScreen() {
  const { can } = useAuth();
  const router = useRouter();
  const params = useSearchParams();
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState<StatusFilter>("");
  const [page, setPage] = useState(1);
  const creating = params.get("new") === "1" && can("suppliers.write");
  const term = useDebounced(search);

  const summary = useApi<DashboardSummary>(can("dashboard.read") ? "/api/v1/admin/dashboard" : null);
  const { data, error, loading } = useApi<Paginated<SupplierListItem>>(
    `/api/v1/admin/suppliers${buildQuery({ search: term, status, page, page_size: 25 })}`,
  );
  const counts = summary.data?.suppliers;
  const filtered = Boolean(term || status);

  return (
    <PageFrame
      wide
      crumbs={[{ label: "Suppliers" }]}
      actions={
        can("suppliers.write") ? (
          <Button variant="primary" icon={Plus} onClick={() => router.push("/suppliers?new=1")}>
            New supplier
          </Button>
        ) : null
      }
    >
      <PageHeader title="Suppliers" description="Supplier integrations and the adapters that speak to them. Client credentials live on connections, never here." />
      <div className="flex flex-wrap items-center gap-2">
        <Segmented<StatusFilter>
          label="Supplier status"
          value={status}
          onChange={(v) => {
            setStatus(v);
            setPage(1);
          }}
          options={[
            { value: "", label: "All", count: counts?.total },
            { value: "active", label: "Active", count: counts ? (counts.by_status.active ?? 0) : undefined },
            { value: "disabled", label: "Disabled", count: counts ? (counts.by_status.disabled ?? 0) : undefined },
          ]}
        />
        <SearchInput
          aria-label="Search suppliers"
          placeholder="Search code, name or slug"
          value={search}
          onChange={(e) => {
            setSearch(e.target.value);
            setPage(1);
          }}
        />
      </div>
      <ErrorBanner message={error} />
      <Card flush>
        {loading && !data ? <Loading rows={5} /> : null}
        {data && data.items.length === 0 ? (
          <EmptyState title={filtered ? "No suppliers match" : "No suppliers yet"}>
            {filtered ? "Try another search or status." : "Add a supplier, then its allowed hosts, before creating connections."}
          </EmptyState>
        ) : null}
        {data && data.items.length > 0 ? (
          <>
            <Table
              head={
                <tr>
                  <Th>Supplier</Th>
                  <Th>Slug</Th>
                  <Th>Adapter</Th>
                  <Th>Operations</Th>
                  <Th>Hosts</Th>
                  <Th>Connections</Th>
                  <Th>Status</Th>
                </tr>
              }
            >
              {data.items.map((s) => (
                <Tr key={s.id}>
                  <Td>
                    <Link href={`/suppliers/${s.id}`} className="group block">
                      <TwoLine primary={<span className="group-hover:underline">{s.supplier_name}</span>} secondary={<span className="font-mono">{s.supplier_code}</span>} />
                    </Link>
                  </Td>
                  <Td className="font-mono text-ink-muted">{s.slug}</Td>
                  <Td>
                    <AdapterState installed={s.adapter_installed} />
                  </Td>
                  <Td className="max-w-64">{s.supported_operations.length ? <Chips items={s.supported_operations} /> : <span className="text-ink-faint">None</span>}</Td>
                  <Td className={s.host_count ? "tabular text-ink-muted" : "text-warn"}>{s.host_count || "None"}</Td>
                  <Td className="tabular text-ink-muted">
                    {s.connection_count}
                    {s.client_count ? <span className="ml-1.5 text-xs text-ink-subtle">{s.client_count} client{s.client_count === 1 ? "" : "s"}</span> : null}
                  </Td>
                  <Td>
                    <Status value={s.status} />
                  </Td>
                </Tr>
              ))}
            </Table>
            <Pagination page={data.page} pageSize={data.page_size} total={data.total} onPage={setPage} />
          </>
        ) : null}
      </Card>
      <CreateSupplierModal open={creating} onClose={() => router.replace("/suppliers")} />
    </PageFrame>
  );
}
