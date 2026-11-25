"use client";

import Link from "next/link";

import { Card } from "@/components/Card";
import { ErrorBanner } from "@/components/ui/Feedback";
import { formatDateTime } from "@/lib/format";
import { useApi } from "@/lib/hooks/useApi";
import type { DashboardSummary } from "@/types/governance";

function Stat({ label, value, sub, href }: { label: string; value: number; sub?: string; href?: string }) {
  const body = (
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm transition-colors hover:border-slate-300">
      <p className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</p>
      <p className="mt-2 text-3xl font-semibold tabular-nums text-slate-900">{value}</p>
      {sub ? <p className="mt-1 text-xs text-slate-500">{sub}</p> : null}
    </div>
  );
  return href ? <Link href={href}>{body}</Link> : body;
}

function breakdown(by: Record<string, number>): string {
  return Object.entries(by)
    .map(([k, v]) => `${v} ${k}`)
    .join(" · ");
}

export function DashboardOverview() {
  const { data, error } = useApi<DashboardSummary>("/api/v1/admin/dashboard");
  if (error) return <ErrorBanner message={error} />;
  if (!data) return null;
  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Stat label="Clients" value={data.clients.total} sub={breakdown(data.clients.by_status)} href="/clients" />
        <Stat label="Suppliers" value={data.suppliers.total} sub={breakdown(data.suppliers.by_status)} href="/suppliers" />
        <Stat label="Connections" value={data.connections.total} sub={breakdown(data.connections_by_environment)} href="/connections" />
        <Stat
          label="Active tokens"
          value={data.active_tokens}
          sub={data.tokens_expiring_30d ? `${data.tokens_expiring_30d} expire within 30 days` : "none expiring soon"}
          href="/tokens"
        />
      </div>
      <Card title="Failed connection tests (24 h)">
        {data.failed_tests_24h.length === 0 ? (
          <p className="text-sm text-slate-500">No failures in the last 24 hours.</p>
        ) : (
          <ul className="divide-y divide-slate-100 text-sm">
            {data.failed_tests_24h.map((f) => (
              <li key={`${f.profile_id}-${f.tested_at}`} className="flex items-center justify-between py-2">
                <Link href={`/connections/${f.profile_id}`} className="font-mono hover:underline">
                  {f.client_code} / {f.profile_code}
                </Link>
                <span className="text-xs text-slate-500">
                  {f.error_code} · {formatDateTime(f.tested_at)}
                </span>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </div>
  );
}
