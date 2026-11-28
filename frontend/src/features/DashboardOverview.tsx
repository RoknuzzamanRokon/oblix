"use client";

import { AlertCircle } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";

import { Card } from "@/components/Card";
import { Dot, EnvBadge, StatusPill } from "@/components/StatusPill";
import { Columns } from "@/components/shell/PageFrame";
import { EmptyState, ErrorBanner, Loading } from "@/components/ui/Feedback";
import { Table, Td, Th, Tr, TwoLine } from "@/components/ui/Table";
import { ActivityFeed } from "@/features/ActivityFeed";
import { RequirePermission } from "@/features/auth/RequirePermission";
import { formatLatency, formatRelative, plural } from "@/lib/format";
import { useApi } from "@/lib/hooks/useApi";
import type { HealthResponse, ReadinessResponse } from "@/types/api";
import type { AttentionItem, DashboardSummary } from "@/types/governance";

function breakdown(by: Record<string, number>, order: string[]): string {
  const parts = order.filter((k) => by[k]).map((k) => `${by[k]} ${k}`);
  return parts.length ? parts.join(" · ") : "none yet";
}

function attentionLink(item: AttentionItem): { href: string; label: string } {
  if (item.resource_type === "profile" && item.resource_id) return { href: `/connections/${item.resource_id}`, label: "Open connection" };
  if (item.resource_type === "supplier" && item.resource_id) return { href: `/suppliers/${item.resource_id}`, label: "View supplier" };
  return { href: "/tokens", label: "Review tokens" };
}

function Inventory({ data }: { data: DashboardSummary }) {
  const cells: { label: string; value: number; sub: string; href: string }[] = [
    { label: "Clients", value: data.clients.total, sub: breakdown(data.clients.by_status, ["active", "suspended", "disabled"]), href: "/clients" },
    { label: "Suppliers", value: data.suppliers.total, sub: `${plural(data.adapters_installed, "adapter")} installed`, href: "/suppliers" },
    { label: "Connections", value: data.connections.total, sub: breakdown(data.connections_by_environment, ["production", "sandbox"]), href: "/connections" },
    {
      label: "Active client tokens",
      value: data.active_tokens,
      sub: data.tokens_expiring_30d ? `${data.tokens_expiring_30d} expire within 30 days` : "none expiring soon",
      href: "/tokens",
    },
  ];
  return (
    <section aria-label="Inventory" className="flex flex-wrap gap-px overflow-hidden rounded-xl border border-line bg-line">
      {cells.map((c) => (
        <Link key={c.label} href={c.href} className="flex min-w-[180px] flex-1 flex-col gap-0.5 bg-surface px-[18px] py-3.5 transition-colors hover:bg-raised">
          <span className="text-xs text-ink-subtle">{c.label}</span>
          <span className="text-xl font-semibold tracking-[-0.01em] tabular">{c.value}</span>
          <span className="text-xs text-ink-subtle">{c.sub}</span>
        </Link>
      ))}
    </section>
  );
}

function Attention({ items }: { items: AttentionItem[] }) {
  return (
    <Card title="Needs attention" meta={items.length ? `${items.length} open` : undefined} flush>
      {items.length === 0 ? (
        <EmptyState title="Nothing needs attention">Every active connection is configured and passing its last test.</EmptyState>
      ) : (
        <ul>
          {items.map((item, i) => {
            const link = attentionLink(item);
            return (
              <li key={`${item.title}-${i}`} className="flex items-start gap-3 border-t border-line-soft px-5 py-3 first:border-t-0">
                <AlertCircle size={16} strokeWidth={2.2} className={item.severity === "error" ? "mt-0.5 shrink-0 text-err-text" : "mt-0.5 shrink-0 text-warn"} aria-hidden />
                <div className="flex min-w-0 flex-1 flex-col gap-0.5">
                  <span className="text-ink">{item.title}</span>
                  <span className="text-xs text-ink-subtle">{item.detail}</span>
                </div>
                <Link href={link.href} className="text-[13px] whitespace-nowrap text-accent-text hover:underline">
                  {link.label}
                </Link>
              </li>
            );
          })}
        </ul>
      )}
    </Card>
  );
}

function Health({ data }: { data: DashboardSummary }) {
  return (
    <Card title="Connection health" meta="Most recent tests" action={<Link href="/connections" className="text-[13px] text-accent-text hover:underline">All connections</Link>} flush>
      {data.health.length === 0 ? (
        <EmptyState title="No connection tests yet">Run a test from any connection page to see results here.</EmptyState>
      ) : (
        <Table
          head={
            <tr>
              <Th>Connection</Th>
              <Th>Env</Th>
              <Th>Last test</Th>
              <Th className="text-right">Latency</Th>
            </tr>
          }
        >
          {data.health.map((h) => (
            <Tr key={h.profile_id}>
              <Td>
                <Link href={`/connections/${h.profile_id}`} className="hover:underline">
                  <TwoLine primary={h.profile_code} secondary={`${h.client_code} → ${h.supplier_name}`} mono />
                </Link>
              </Td>
              <Td>
                <EnvBadge env={h.environment} />
              </Td>
              <Td>
                <span className="inline-flex items-center gap-2 text-ink-soft">
                  <Dot tone={h.status === "success" ? "ok" : "error"} />
                  {h.status === "success" ? formatRelative(h.tested_at) : `${h.error_code ?? "Failed"} · ${formatRelative(h.tested_at)}`}
                </span>
              </Td>
              <Td className="text-right font-mono text-ink-subtle">{formatLatency(h.latency_ms)}</Td>
            </Tr>
          ))}
        </Table>
      )}
    </Card>
  );
}

function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <li className="flex items-center justify-between gap-3 border-t border-line-soft py-2 first:border-t-0">
      <span className="text-ink-subtle">{label}</span>
      <span className="text-right">{children}</span>
    </li>
  );
}

function SystemCard({ data }: { data: DashboardSummary }) {
  const health = useApi<HealthResponse>("/api/v1/health");
  const ready = useApi<ReadinessResponse>("/api/v1/health/ready");
  const apiOk = health.data?.status === "ok";
  const dbOk = ready.data?.database === "ok";
  return (
    <Card title="System">
      <ul className="text-[13px]">
        <Row label="API">{health.loading ? "…" : <StatusPill tone={apiOk ? "ok" : "error"}>{apiOk ? "Healthy" : "Unavailable"}</StatusPill>}</Row>
        <Row label="Database">
          {ready.loading ? "…" : (
            <StatusPill tone={dbOk ? "ok" : "error"}>
              {data.system.database}
              {data.system.schema_revision ? ` · ${data.system.schema_revision}` : ""}
            </StatusPill>
          )}
        </Row>
        <Row label="Encryption key">
          {data.system.active_key_version ? (
            <span className="font-mono text-ink-muted">{data.system.active_key_version} active</span>
          ) : (
            <StatusPill tone="error">Not configured</StatusPill>
          )}
        </Row>
        <Row label="Environment">
          <span className="font-mono text-ink-muted">{data.system.environment}</span>
        </Row>
        <Row label="Version">
          <span className="font-mono text-ink-muted">{data.system.version}</span>
        </Row>
      </ul>
    </Card>
  );
}

export function DashboardOverview() {
  const { data, error } = useApi<DashboardSummary>("/api/v1/admin/dashboard");
  if (error) return <ErrorBanner message={error} />;
  if (!data) return <Loading rows={6} />;
  return (
    <>
      <Inventory data={data} />
      <Columns
        main={
          <>
            <Attention items={data.attention} />
            <Health data={data} />
          </>
        }
        side={
          <>
            <SystemCard data={data} />
            <RequirePermission permission="audit.read">
              <ActivityFeed />
            </RequirePermission>
          </>
        }
      />
    </>
  );
}
