"use client";

import { ChevronRight } from "lucide-react";
import Link from "next/link";
import { Fragment, useState } from "react";

import { Card } from "@/components/Card";
import { PageHeader } from "@/components/PageHeader";
import { PageFrame } from "@/components/shell/PageFrame";
import { cn } from "@/components/ui/cn";
import { EmptyState, ErrorBanner, Loading } from "@/components/ui/Feedback";
import { FilterSelect } from "@/components/ui/FilterSelect";
import { Pagination } from "@/components/ui/Pagination";
import { SearchInput } from "@/components/ui/SearchInput";
import { Table, Td, Th } from "@/components/ui/Table";
import { useAuth } from "@/features/auth/AuthProvider";
import { NoAccess } from "@/features/auth/RequirePermission";
import { formatDateTime, formatRelative } from "@/lib/format";
import { buildQuery, useApi, useDebounced } from "@/lib/hooks/useApi";
import type { Paginated } from "@/types/api";
import type { AuditLog } from "@/types/governance";

const RESOURCE_TYPES = [
  { value: "profile", label: "Connection" },
  { value: "client", label: "Client" },
  { value: "supplier", label: "Supplier" },
  { value: "client_api_token", label: "Token" },
  { value: "admin_user", label: "Administrator" },
];

const ACTION_GROUPS = [
  { value: "auth.", label: "Sign-in" },
  { value: "credential.", label: "Credentials" },
  { value: "token.", label: "Tokens" },
  { value: "profile.", label: "Connections" },
  { value: "client.", label: "Clients" },
  { value: "supplier.", label: "Suppliers" },
  { value: "connection_test.", label: "Connection tests" },
];

function resourceHref(a: AuditLog): string | null {
  if (!a.resource_id) return null;
  if (a.resource_type === "profile") return `/connections/${a.resource_id}`;
  if (a.resource_type === "client") return `/clients/${a.resource_id}`;
  if (a.resource_type === "supplier") return `/suppliers/${a.resource_id}`;
  return null;
}

function tone(action: string): string {
  if (/(fail|denied|revoke|delete|disable|lock)/.test(action)) return "text-err-text";
  if (/(credential|rotate|token)/.test(action)) return "text-warn";
  return "text-ink";
}

function MetaValue({ value }: { value: unknown }) {
  if (value === null || value === undefined) return <span className="text-ink-faint">null</span>;
  if (Array.isArray(value)) return <span>{value.map((v) => String(v)).join(", ") || "[]"}</span>;
  if (typeof value === "object") return <span className="whitespace-pre-wrap">{JSON.stringify(value, null, 2)}</span>;
  return <span>{String(value)}</span>;
}

export function AuditScreen() {
  const { can } = useAuth();
  const allowed = can("audit.read");
  const [search, setSearch] = useState("");
  const [group, setGroup] = useState("");
  const [resourceType, setResourceType] = useState("");
  const [page, setPage] = useState(1);
  const [open, setOpen] = useState<number | null>(null);
  const term = useDebounced(search);
  const action = term || group;
  const { data, error, loading } = useApi<Paginated<AuditLog>>(
    allowed ? `/api/v1/admin/audit-logs${buildQuery({ action, resource_type: resourceType, page, page_size: 50 })}` : null,
  );

  return (
    <PageFrame wide crumbs={[{ label: "Audit log" }]}>
      <PageHeader title="Audit log" description="Append-only record of security-relevant actions. Secrets never appear here, and rows are never edited or deleted." />
      {!allowed ? (
        <NoAccess />
      ) : (
        <>
          <div className="flex flex-wrap items-center gap-2">
            <SearchInput
              aria-label="Action prefix"
              className="font-mono"
              placeholder="Action prefix, e.g. credential."
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
            />
            <FilterSelect
              label="Action"
              value={search ? "" : group}
              onChange={(v) => {
                setGroup(v);
                setSearch("");
                setPage(1);
              }}
              options={ACTION_GROUPS}
            />
            <FilterSelect
              label="Resource"
              value={resourceType}
              onChange={(v) => {
                setResourceType(v);
                setPage(1);
              }}
              options={RESOURCE_TYPES}
            />
          </div>
          <ErrorBanner message={error} />
          <Card flush>
            {loading && !data ? <Loading rows={8} /> : null}
            {data && data.items.length === 0 ? <EmptyState title="No audit events match">Clear a filter to see more.</EmptyState> : null}
            {data && data.items.length > 0 ? (
              <>
                <Table
                  head={
                    <tr>
                      <Th className="w-8" />
                      <Th>Time</Th>
                      <Th>Actor</Th>
                      <Th>Action</Th>
                      <Th>Resource</Th>
                      <Th>IP</Th>
                    </tr>
                  }
                >
                  {data.items.map((a) => {
                    const expanded = open === a.id;
                    const href = resourceHref(a);
                    const meta = Object.entries(a.safe_metadata ?? {});
                    return (
                      <Fragment key={a.id}>
                        <tr className={cn("border-t border-line-soft transition-colors hover:bg-raised", expanded && "bg-raised")}>
                          <Td className="pr-0">
                            <button
                              type="button"
                              aria-expanded={expanded}
                              aria-label={expanded ? "Hide details" : "Show details"}
                              onClick={() => setOpen(expanded ? null : a.id)}
                              className="rounded p-0.5 text-ink-faint hover:bg-overlay hover:text-ink"
                            >
                              <ChevronRight size={14} className={cn("transition-transform", expanded && "rotate-90")} aria-hidden />
                            </button>
                          </Td>
                          <Td className="whitespace-nowrap text-ink-subtle" title={formatDateTime(a.created_at)}>
                            {formatRelative(a.created_at)}
                          </Td>
                          <Td>
                            <span className="text-ink-muted">{a.actor_label ?? a.actor_type}</span>
                            {a.actor_label ? <span className="ml-1.5 text-xs text-ink-faint">{a.actor_type}</span> : null}
                          </Td>
                          <Td className={cn("font-mono text-xs", tone(a.action))}>{a.action}</Td>
                          <Td className="font-mono text-xs text-ink-subtle">
                            {a.resource_type ? (
                              href ? (
                                <Link href={href} className="hover:text-ink hover:underline">
                                  {a.resource_type}#{a.resource_id}
                                </Link>
                              ) : (
                                `${a.resource_type}#${a.resource_id ?? ""}`
                              )
                            ) : (
                              <span className="text-ink-faint">—</span>
                            )}
                          </Td>
                          <Td className="font-mono text-xs text-ink-subtle">{a.ip_address ?? "—"}</Td>
                        </tr>
                        {expanded ? (
                          <tr className="bg-[#0c0d0e]">
                            <td colSpan={6} className="px-5 py-4">
                              <dl className="grid gap-x-6 gap-y-2 text-xs sm:grid-cols-[10rem_1fr]">
                                <dt className="text-ink-subtle">Time</dt>
                                <dd className="font-mono text-ink-muted">{formatDateTime(a.created_at)}</dd>
                                <dt className="text-ink-subtle">Request ID</dt>
                                <dd className="font-mono text-ink-muted">{a.request_id ?? "—"}</dd>
                                {a.client_id ? (
                                  <>
                                    <dt className="text-ink-subtle">Client</dt>
                                    <dd>
                                      <Link href={`/clients/${a.client_id}`} className="font-mono text-accent-text hover:underline">
                                        client#{a.client_id}
                                      </Link>
                                    </dd>
                                  </>
                                ) : null}
                                {meta.length === 0 ? (
                                  <>
                                    <dt className="text-ink-subtle">Metadata</dt>
                                    <dd className="text-ink-faint">None</dd>
                                  </>
                                ) : (
                                  meta.map(([k, v]) => (
                                    <Fragment key={k}>
                                      <dt className="font-mono text-ink-subtle">{k}</dt>
                                      <dd className="font-mono break-all text-ink-muted">
                                        <MetaValue value={v} />
                                      </dd>
                                    </Fragment>
                                  ))
                                )}
                              </dl>
                            </td>
                          </tr>
                        ) : null}
                      </Fragment>
                    );
                  })}
                </Table>
                <Pagination page={data.page} pageSize={data.page_size} total={data.total} onPage={setPage} />
              </>
            ) : null}
          </Card>
        </>
      )}
    </PageFrame>
  );
}
