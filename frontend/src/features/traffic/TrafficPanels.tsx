"use client";

import { AlertCircle, CheckCircle2, Check, Copy, ShieldAlert, Timer, X } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { Card } from "@/components/Card";
import { cn } from "@/components/ui/cn";
import { Loading } from "@/components/ui/Feedback";
import { Segmented } from "@/components/ui/Segmented";
import { Table, Td, Th } from "@/components/ui/Table";
import { formatClock, formatLatency, formatRelative, parseUtc } from "@/lib/format";
import {
  ACCENT,
  ClientTag,
  CodeBadge,
  ColorDot,
  ERR,
  PROBLEM_TEXT,
  ResultBadge,
  SLOW_MS,
  ShareBar,
  Spark,
  fmt,
  formatPct,
  latColor,
  latTone,
  opLabel,
  routeKey,
  shortRoute,
  successColor,
  successTone,
} from "@/features/traffic/trafficUi";
import type { TrafficEndpoint, TrafficEvent, TrafficProblem, TrafficResponse } from "@/types/traffic";

export type ClientMeta = { id: number; code: string; name: string; color: string };
export type MetaOf = (clientId: number) => ClientMeta;

/** Narrows the live requests list: by client, supplier and/or route. */
export type LiveFilter = { clientId: number | null; supplier: string | null; route: string | null; label: string };

export type Metric = "calls" | "p95" | "err";

/* ---------------------------------------------------------------- KPIs */

export function KpiStrip({ data, all, scopeCode, metaOf }: { data: TrafficResponse | null; all: boolean; scopeCode: string | null; metaOf: MetaOf }) {
  const s = data?.summary;
  const pm = s?.per_minute ?? [];
  const last = pm.at(-1) ?? 0;
  const prev = pm.at(-2) ?? 0;
  const delta = prev ? ((last - prev) / prev) * 100 : null;
  const succ = s?.success_rate != null ? s.success_rate * 100 : null;
  const supplierFailed = s ? s.failed - s.blocked : 0;
  const activeClients = data?.clients.filter((c) => c.last_minute > 0).length ?? 0;
  const activeSuppliers = data?.suppliers.filter((x) => x.last_minute > 0).length ?? 0;
  const serverNow = data ? parseUtc(data.generated_at).getTime() : 0;
  const activeApps = data?.apps.filter((a) => serverNow - parseUtc(a.last_at).getTime() < 60_000).length ?? 0;
  const win = data?.window_minutes ?? 60;

  return (
    <section
      aria-label="Summary"
      className="grid grid-cols-2 gap-px overflow-hidden rounded-xl border border-line bg-line md:grid-cols-3 xl:grid-cols-[repeat(5,minmax(0,1fr))_minmax(0,1.9fr)]"
    >
      <Kpi
        label="Calls · last minute"
        value={data ? fmt(last) : "–"}
        foot={
          delta === null ? (
            "no calls the minute before"
          ) : (
            <>
              <span className={cn("font-mono text-[11px] font-medium", delta >= 0 ? "text-ok-text" : "text-warn")}>
                {delta >= 0 ? "▲" : "▼"} {Math.abs(delta).toFixed(1)}%
              </span>{" "}
              vs previous minute
            </>
          )
        }
      />
      <Kpi
        label={`Success · ${win} min`}
        value={<span className={succ === null ? undefined : successTone(succ)}>{succ === null ? "—" : formatPct(succ)}</span>}
        foot={
          <span className="mt-1 block h-1 overflow-hidden rounded bg-line">
            <i className="block h-full rounded" style={{ width: `${succ ?? 100}%`, background: succ === null ? "var(--color-line-strong)" : successColor(succ) }} />
          </span>
        }
      />
      <Kpi
        label={`p95 latency · ${win} min`}
        value={
          s?.p95_ms != null ? (
            <>
              <span className={latTone(s.p95_ms)}>{s.p95_ms >= 1000 ? (s.p95_ms / 1000).toFixed(1) : s.p95_ms}</span>
              <small className="ml-0.5 text-[13px] font-medium text-ink-subtle">{s.p95_ms >= 1000 ? "s" : "ms"}</small>
            </>
          ) : (
            "—"
          )
        }
        foot={s?.p50_ms != null ? `p50 ${formatLatency(s.p50_ms)} · target < ${SLOW_MS / 1000} s` : " "}
      />
      <Kpi
        label={`Errors · ${win} min`}
        value={<span className={s?.failed ? "text-err-text" : undefined}>{s ? fmt(s.failed) : "–"}</span>}
        foot={s?.failed ? `${fmt(supplierFailed)} supplier failed · ${fmt(s.blocked)} blocked` : "No failed calls"}
      />
      <Kpi
        label="Active now"
        value={
          <>
            {all ? activeClients : activeSuppliers}
            <small className="ml-1 text-[13px] font-medium text-ink-subtle">{all ? "clients" : "suppliers"}</small>
          </>
        }
        foot={all ? `${activeSuppliers} suppliers in the last minute` : `${activeApps} app${activeApps === 1 ? "" : "s"} · ${scopeCode ?? ""}`}
      />
      <div className="col-span-2 flex min-w-0 flex-col bg-surface px-4 py-3.5 md:col-span-3 xl:col-span-1">
        <div className="flex justify-between gap-2 text-[11.5px] text-ink-subtle">
          <span>Calls per minute</span>
          <span className="text-ink-faint">{all ? `${win} min · stacked by client` : `${win} min · failed in red`}</span>
        </div>
        <CallsChart data={data} all={all} metaOf={metaOf} />
      </div>
    </section>
  );
}

function Kpi({ label, value, foot }: { label: string; value: React.ReactNode; foot: React.ReactNode }) {
  return (
    <div className="flex min-w-0 flex-col bg-surface px-4 py-3.5">
      <span className="text-[11.5px] text-ink-subtle">{label}</span>
      <span className="mt-2 font-mono text-2xl leading-tight font-semibold tracking-[-0.02em] whitespace-nowrap tabular">{value}</span>
      <span className="mt-1 truncate text-[11.5px] text-ink-subtle">{foot}</span>
    </div>
  );
}

type Series = { key: string; label: string; color: string; values: number[] };

function CallsChart({ data, all, metaOf }: { data: TrafficResponse | null; all: boolean; metaOf: MetaOf }) {
  const [hover, setHover] = useState<{ i: number; x: number; y: number } | null>(null);
  if (!data) return <div className="mt-1.5 h-14.5" />;
  const n = data.summary.per_minute.length;
  const series: Series[] = all
    ? data.clients.map((c) => ({ key: String(c.client_id), label: metaOf(c.client_id).code, color: metaOf(c.client_id).color, values: c.per_minute }))
    : [
        { key: "ok", label: "Succeeded", color: ACCENT, values: data.summary.per_minute.map((v, i) => v - (data.summary.failed_per_minute[i] ?? 0)) },
        { key: "failed", label: "Failed", color: ERR, values: data.summary.failed_per_minute },
      ];
  const W = 360;
  const H = 58;
  const bw = W / Math.max(1, n);
  const max = Math.max(1, ...data.summary.per_minute);
  const bars: React.ReactNode[] = [];
  for (let i = 0; i < n; i++) {
    let y = H;
    for (const s of series) {
      const v = s.values[i] ?? 0;
      if (!v) continue;
      const bh = (v / max) * (H - 4);
      y -= bh;
      bars.push(
        <rect key={`${s.key}-${i}`} x={i * bw + 0.6} y={y} width={Math.max(0.5, bw - 1.2)} height={bh} fill={s.color} opacity={i === n - 1 ? 0.55 : 0.92} />,
      );
    }
  }
  const tipRows = hover ? series.filter((s) => (s.values[hover.i] ?? 0) > 0) : [];
  const minsAgo = hover ? n - 1 - hover.i : 0;

  return (
    <>
      <svg
        viewBox={`0 0 ${W} ${H}`}
        preserveAspectRatio="none"
        className="mt-1.5 block h-14.5 w-full"
        role="img"
        aria-label={`${fmt(data.summary.total)} calls in the last ${data.window_minutes} minutes`}
        onMouseLeave={() => setHover(null)}
      >
        {bars}
        {Array.from({ length: n }, (_, i) => (
          <rect key={`hit-${i}`} x={i * bw} y={0} width={bw} height={H} fill="transparent" onMouseMove={(e) => setHover({ i, x: e.clientX, y: e.clientY })} />
        ))}
      </svg>
      {hover ? (
        <div
          className="pointer-events-none fixed z-50 min-w-37.5 rounded-lg border border-line-dialog bg-dialog px-2.5 py-2 text-[11.5px] shadow-[0_10px_30px_var(--color-shadow)]"
          style={{ left: Math.min(window.innerWidth - 180, hover.x + 12), top: hover.y + 14 }}
        >
          <div className="mb-1 font-semibold text-ink">
            {minsAgo === 0 ? "This minute (partial)" : `${minsAgo} min ago`} · {fmt(data.summary.per_minute[hover.i] ?? 0)} calls
          </div>
          {tipRows.map((s) => (
            <div key={s.key} className="flex items-center justify-between gap-3">
              <span className="flex items-center gap-1.5 text-ink-subtle">
                <ColorDot color={s.color} />
                {s.label}
              </span>
              <b className="font-mono text-ink">{fmt(s.values[hover.i] ?? 0)}</b>
            </div>
          ))}
        </div>
      ) : null}
    </>
  );
}

/* ---------------------------------------------------------------- Clients */

export function ClientsTable({ data, metaOf, onPick }: { data: TrafficResponse; metaOf: MetaOf; onPick: (clientId: number) => void }) {
  return (
    <Card flush title="Clients" meta="Every client side by side · click a row to focus on it">
      {data.clients.length === 0 ? (
        <p className="px-5 py-4 text-[13px] text-ink-subtle">No traffic in this environment.</p>
      ) : (
        <Table
          head={
            <tr>
              <Th>Client</Th>
              <Th>Consuming app</Th>
              <Th className="text-right">Calls / min</Th>
              <Th className="min-w-50">Calls · {data.window_minutes} min · share</Th>
              <Th>Trend</Th>
              <Th className="text-right">Success</Th>
              <Th className="text-right">p95</Th>
              <Th className="text-right">Errors</Th>
              <Th className="text-right">Last call</Th>
            </tr>
          }
        >
          {data.clients.map((c) => {
            const m = metaOf(c.client_id);
            const apps = data.apps.filter((a) => a.client_id === c.client_id);
            const top = apps[0];
            const succ = c.count ? ((c.count - c.failed) / c.count) * 100 : 100;
            return (
              <tr
                key={c.client_id}
                tabIndex={0}
                onClick={() => onPick(c.client_id)}
                onKeyDown={(e) => (e.key === "Enter" ? onPick(c.client_id) : undefined)}
                className="cursor-pointer border-t border-line-soft whitespace-nowrap hover:bg-raised"
              >
                <Td>
                  <ClientTag code={m.code} name={m.name} color={m.color} />
                </Td>
                <Td>
                  <div className="leading-snug">
                    <span className="text-ink">{top?.token_name ?? "—"}</span>
                    {apps.length > 1 ? <span className="ml-1.5 text-xs text-ink-faint">+{apps.length - 1} more</span> : null}
                  </div>
                  <div className="font-mono text-[11px] text-ink-faint">{top?.token_prefix ? `${top.token_prefix}…` : " "}</div>
                </Td>
                <Td className="text-right font-mono text-xs">{fmt(c.last_minute)}</Td>
                <Td>
                  <ShareBar count={c.count} total={data.summary.total} color={m.color} />
                </Td>
                <Td>
                  <Spark values={c.per_minute.slice(0, -1)} color={m.color} />
                </Td>
                <Td className={cn("text-right font-mono text-xs", successTone(succ))}>{formatPct(succ)}</Td>
                <Td className={cn("text-right font-mono text-xs", latTone(c.p95_ms))}>{formatLatency(c.p95_ms)}</Td>
                <Td className={cn("text-right font-mono text-xs", c.failed ? "text-err-text" : "text-ink-subtle")}>{fmt(c.failed)}</Td>
                <Td className="text-right text-xs text-ink-subtle">{formatRelative(c.last_at)}</Td>
              </tr>
            );
          })}
        </Table>
      )}
    </Card>
  );
}

/* ---------------------------------------------------------------- Client × supplier */

export function MatrixCard({
  data,
  metaOf,
  metric,
  onMetric,
  filter,
  onCell,
}: {
  data: TrafficResponse;
  metaOf: MetaOf;
  metric: Metric;
  onMetric: (m: Metric) => void;
  filter: LiveFilter | null;
  onCell: (clientId: number, supplier: string) => void;
}) {
  const sups = data.suppliers;
  const cells = new Map(data.cells.map((c) => [`${c.client_id}|${c.supplier_slug}`, c]));
  const maxCalls = Math.max(1, ...data.cells.map((c) => c.count));

  return (
    <Card
      flush
      title="Client × supplier"
      meta="Which client is hitting which supplier · click a cell to filter live requests"
      action={
        <Segmented<Metric>
          label="Matrix metric"
          value={metric}
          onChange={onMetric}
          options={[
            { value: "calls", label: "Calls" },
            { value: "p95", label: "p95 latency" },
            { value: "err", label: "Error rate" },
          ]}
        />
      }
    >
      {sups.length === 0 ? (
        <p className="px-5 py-4 text-[13px] text-ink-subtle">No supplier calls in this window.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-center text-[13px]">
            <thead>
              <tr className="text-xs text-ink-subtle">
                <th className="sticky left-0 z-1 bg-surface py-2.5 pr-3 pl-5 text-left font-medium">Client</th>
                {sups.map((s) => (
                  <th key={s.supplier_slug} className="px-2.5 py-2.5 font-mono text-[11px] font-medium whitespace-nowrap">
                    {s.supplier_slug}
                  </th>
                ))}
                <th className="py-2.5 pr-5 pl-3 text-right font-medium" title="Every call, including routes that reach no supplier">
                  Total
                </th>
              </tr>
            </thead>
            <tbody>
              {data.clients.map((c) => {
                const m = metaOf(c.client_id);
                return (
                  <tr key={c.client_id} className="border-t border-line-soft">
                    <td className="sticky left-0 z-1 bg-surface py-2 pr-3 pl-5 text-left whitespace-nowrap">
                      <ClientTag code={m.code} name={m.name} color={m.color} />
                    </td>
                    {sups.map((s) => {
                      const k = cells.get(`${c.client_id}|${s.supplier_slug}`);
                      if (!k) {
                        return (
                          <td key={s.supplier_slug} className="px-2.5 py-2">
                            <div className="min-w-19 py-1.75 font-mono text-xs text-ink-faint">—</div>
                          </td>
                        );
                      }
                      const er = k.count ? (k.failed / k.count) * 100 : 0;
                      let bg: string;
                      let main: string;
                      let sub: string;
                      if (metric === "calls") {
                        bg = `color-mix(in srgb, ${m.color} ${Math.round(8 + Math.sqrt(k.count / maxCalls) * 62)}%, transparent)`;
                        main = fmt(k.count);
                        sub = `${formatLatency(k.p95_ms)} p95`;
                      } else if (metric === "p95") {
                        bg = `color-mix(in srgb, ${latColor(k.p95_ms ?? 0)} 22%, transparent)`;
                        main = formatLatency(k.p95_ms);
                        sub = `${fmt(k.count)} calls`;
                      } else {
                        bg = er
                          ? `color-mix(in srgb, var(--color-err) ${Math.min(60, 15 + er * 12)}%, transparent)`
                          : "color-mix(in srgb, var(--color-ok) 10%, transparent)";
                        main = er ? `${er.toFixed(2)}%` : "0%";
                        sub = `${k.failed} / ${fmt(k.count)}`;
                      }
                      const on = filter?.clientId === c.client_id && filter.supplier === s.supplier_slug && !filter.route;
                      return (
                        <td key={s.supplier_slug} className="px-2.5 py-2">
                          <button
                            type="button"
                            onClick={() => onCell(c.client_id, s.supplier_slug)}
                            title={`${m.code} → ${s.supplier_slug}: ${fmt(k.count)} calls, p95 ${formatLatency(k.p95_ms)}, ${k.failed} errors`}
                            className={cn(
                              "w-full min-w-19 rounded-lg border px-1.5 py-1.75 font-mono text-xs font-medium text-ink transition-transform hover:-translate-y-px hover:border-accent",
                              on ? "border-accent outline-2 outline-accent" : "border-transparent",
                            )}
                            style={{ background: bg }}
                          >
                            {main}
                            <small className="mt-px block text-[10px] font-normal text-ink-soft">{sub}</small>
                          </button>
                        </td>
                      );
                    })}
                    <td className="py-2 pr-5 pl-3 text-right font-mono text-xs">{fmt(c.count)}</td>
                  </tr>
                );
              })}
            </tbody>
            <tfoot>
              <tr className="border-t border-line font-mono text-[11.5px] text-ink-subtle">
                <td className="sticky left-0 z-1 bg-surface py-2 pr-3 pl-5 text-left font-sans">All clients</td>
                {sups.map((s) => (
                  <td key={s.supplier_slug} className="px-2.5 py-2">
                    {fmt(s.count)}
                    <br />
                    <span className={latTone(s.p95_ms)}>{formatLatency(s.p95_ms)}</span>
                  </td>
                ))}
                <td className="py-2 pr-5 pl-3 text-right">{fmt(data.summary.total)}</td>
              </tr>
            </tfoot>
          </table>
        </div>
      )}
    </Card>
  );
}

/* ---------------------------------------------------------------- Routes (one client) */

export function RoutesTable({
  data,
  clientLabel,
  filter,
  onPick,
}: {
  data: TrafficResponse;
  clientLabel: string;
  filter: LiveFilter | null;
  onPick: (e: TrafficEndpoint) => void;
}) {
  return (
    <Card flush title="Suppliers" meta={`Where ${clientLabel} sends its calls · click a row to filter live requests`}>
      {data.endpoints.length === 0 ? (
        <p className="px-5 py-4 text-[13px] text-ink-subtle">No traffic in this environment.</p>
      ) : (
        <Table
          head={
            <tr>
              <Th>Supplier operation</Th>
              <Th>Endpoint</Th>
              <Th className="text-right">Calls / min</Th>
              <Th className="min-w-50">Calls · {data.window_minutes} min · share</Th>
              <Th className="text-right">p50</Th>
              <Th className="text-right">p95</Th>
              <Th className="text-right">Errors</Th>
              <Th className="text-right">Last</Th>
            </tr>
          }
        >
          {data.endpoints.map((e) => {
            const key = routeKey(e);
            return (
              <tr
                key={key}
                tabIndex={0}
                onClick={() => onPick(e)}
                onKeyDown={(ev) => (ev.key === "Enter" ? onPick(e) : undefined)}
                className={cn("cursor-pointer border-t border-line-soft whitespace-nowrap hover:bg-raised", filter?.route === key && "bg-accent/8")}
              >
                <Td className="font-mono text-xs font-medium">{opLabel(e)}</Td>
                <Td className="font-mono text-[11.5px] text-ink-subtle">{shortRoute(e)}</Td>
                <Td className="text-right font-mono text-xs">{fmt(e.last_minute)}</Td>
                <Td>
                  <ShareBar count={e.count} total={data.summary.total} color={ACCENT} />
                </Td>
                <Td className="text-right font-mono text-xs">{formatLatency(e.p50_ms)}</Td>
                <Td className={cn("text-right font-mono text-xs", latTone(e.p95_ms))}>{formatLatency(e.p95_ms)}</Td>
                <Td className={cn("text-right font-mono text-xs", e.failed ? "text-err-text" : "text-ink-subtle")}>{fmt(e.failed)}</Td>
                <Td className="text-right">
                  <span title={e.last_error_code ?? undefined}>
                    <CodeBadge code={e.last_http_status} ok={e.last_status === "success"} />
                  </span>
                </Td>
              </tr>
            );
          })}
        </Table>
      )}
    </Card>
  );
}

/* ---------------------------------------------------------------- Live requests */

const LIVE_ROWS = 30;

export function LiveRequests({
  events,
  loading,
  all,
  metaOf,
  filter,
  onClearFilter,
  errOnly,
  onErrOnly,
  query,
  onQuery,
  fresh,
}: {
  events: TrafficEvent[];
  loading: boolean;
  all: boolean;
  metaOf: MetaOf;
  filter: LiveFilter | null;
  onClearFilter: () => void;
  errOnly: boolean;
  onErrOnly: (v: boolean) => void;
  query: string;
  onQuery: (v: string) => void;
  fresh: Set<number>;
}) {
  const [copied, setCopied] = useState<string | null>(null);
  const q = query.trim().toLowerCase();
  const rows: TrafficEvent[] = [];
  for (const e of events) {
    if (rows.length >= LIVE_ROWS) break;
    if (errOnly && e.status === "success") continue;
    if (filter) {
      if (filter.clientId !== null && e.client_id !== filter.clientId) continue;
      if (filter.supplier && e.supplier_slug !== filter.supplier) continue;
      if (filter.route && routeKey(e) !== filter.route) continue;
    }
    if (q) {
      const m = metaOf(e.client_id);
      const hay = [m.code, m.name, e.token_name, opLabel(e), e.endpoint, e.request_id, e.http_status, e.error_code].join(" ").toLowerCase();
      if (!hay.includes(q)) continue;
    }
    rows.push(e);
  }

  async function copy(id: string) {
    try {
      await navigator.clipboard.writeText(id);
      setCopied(id);
      setTimeout(() => setCopied((c) => (c === id ? null : c)), 900);
    } catch {
      /* clipboard blocked: nothing to do */
    }
  }

  return (
    <Card
      flush
      title="Live requests"
      meta="Newest first · payloads and credentials are never stored"
      action={
        <div className="flex flex-wrap items-center gap-2.5">
          {filter ? (
            <span className="inline-flex items-center gap-1.5 rounded-full border border-accent bg-accent/12 py-0.5 pr-1 pl-2.5 font-mono text-xs text-accent-text">
              {filter.label}
              <button type="button" onClick={onClearFilter} aria-label="Clear filter" className="rounded-full p-0.5 hover:bg-accent/20">
                <X size={12} aria-hidden />
              </button>
            </span>
          ) : null}
          <label className="inline-flex cursor-pointer items-center gap-1.5 text-xs text-ink-subtle select-none">
            <input type="checkbox" checked={errOnly} onChange={(e) => onErrOnly(e.target.checked)} className="accent-err" />
            Errors only
          </label>
          <input
            id="traffic-filter"
            value={query}
            onChange={(e) => onQuery(e.target.value)}
            placeholder="Filter by client, supplier, ID…"
            autoComplete="off"
            aria-label="Filter live requests"
            className="w-50 rounded-lg border border-line-field bg-field px-2.5 py-1 text-xs text-ink outline-none focus:border-accent/70"
          />
        </div>
      }
    >
      {loading ? (
        <Loading rows={6} />
      ) : (
        <div className="max-h-160 overflow-auto">
          <table className="w-full border-collapse text-[13px]">
            <thead className="sticky top-0 z-1 bg-surface text-left text-xs text-ink-subtle">
              <tr>
                <Th>Time</Th>
                {all ? <Th>Client</Th> : null}
                <Th>App</Th>
                <Th>Operation</Th>
                <Th>Result</Th>
                <Th className="text-right">Latency</Th>
                <Th>Request ID</Th>
              </tr>
            </thead>
            <tbody>
              {rows.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-5 py-6 text-[13px] text-ink-subtle">
                    {events.length === 0 ? "No calls yet." : `No requests among the last ${fmt(events.length)} calls match these filters.`}
                  </td>
                </tr>
              ) : (
                rows.map((e) => {
                  const m = metaOf(e.client_id);
                  return (
                    <tr key={e.id} className={cn("group border-t border-line-soft whitespace-nowrap hover:bg-raised", fresh.has(e.id) && "row-in")}>
                      <Td className="font-mono text-xs text-ink-faint">{formatClock(e.created_at)}</Td>
                      {all ? (
                        <Td>
                          <ClientTag code={m.code} color={m.color} />
                        </Td>
                      ) : null}
                      <Td className="max-w-56 truncate">
                        {e.token_name ?? "—"}
                        {e.environment === "sandbox" ? (
                          <span className="ml-1.5 rounded-md bg-accent/12 px-1.5 py-px font-mono text-[11px] text-accent-text">sandbox</span>
                        ) : null}
                      </Td>
                      <Td className="font-mono text-xs font-medium" title={shortRoute(e)}>
                        {opLabel(e)}
                      </Td>
                      <Td>
                        <ResultBadge e={e} />
                      </Td>
                      <Td className="text-right">
                        <span className="inline-flex items-center justify-end gap-2 font-mono text-xs font-medium">
                          <span className={latTone(e.latency_ms)}>{formatLatency(e.latency_ms)}</span>
                          <span className="h-1 w-11.5 overflow-hidden rounded-sm bg-line">
                            <i className="block h-full" style={{ width: `${Math.min(100, (e.latency_ms / (2 * SLOW_MS)) * 100)}%`, background: latColor(e.latency_ms) }} />
                          </span>
                        </span>
                      </Td>
                      <Td>
                        {e.request_id ? (
                          <span className="flex items-center gap-1.5 font-mono text-[11.5px] text-ink-faint">
                            {e.request_id.slice(0, 12)}…
                            <button
                              type="button"
                              onClick={() => void copy(e.request_id!)}
                              title="Copy request ID"
                              aria-label="Copy request ID"
                              className="text-ink-subtle opacity-0 transition-opacity group-hover:opacity-100 focus-visible:opacity-100"
                            >
                              {copied === e.request_id ? <Check size={12} className="text-ok-text" aria-hidden /> : <Copy size={12} aria-hidden />}
                            </button>
                          </span>
                        ) : (
                          <span className="text-ink-faint">—</span>
                        )}
                      </Td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  );
}

/* ---------------------------------------------------------------- Problems */

export function ProblemsCard({ data, metaOf }: { data: TrafficResponse | null; metaOf: MetaOf }) {
  const slow = (data?.endpoints ?? []).filter((e) => e.supplier_slug && (e.p95_ms ?? 0) > SLOW_MS).sort((a, b) => (b.p95_ms ?? 0) - (a.p95_ms ?? 0));
  return (
    <Card flush title="Problems" meta={data ? `last ${data.window_minutes} min` : undefined}>
      {!data ? (
        <Loading rows={3} />
      ) : (
        <>
          {data.problems.length === 0 ? (
            <p className="flex items-center gap-2.5 px-4 py-3.5 text-[13px] text-ink-subtle">
              <CheckCircle2 size={18} className="text-ok-text" aria-hidden />
              No failed calls in this window.
            </p>
          ) : (
            <ul className="flex flex-col px-2 py-1.5">
              {data.problems.slice(0, 6).map((p) => (
                <ProblemRow key={`${p.client_id}-${p.error_code}-${p.operation}-${p.supplier_slug}`} p={p} code={metaOf(p.client_id).code} />
              ))}
            </ul>
          )}
          <div className="px-4 pt-3 pb-0.5 text-[11px] tracking-[0.06em] text-ink-faint uppercase">Latency watch · p95 over {SLOW_MS / 1000} s</div>
          {slow.length === 0 ? (
            <p className="px-4 pt-1.5 pb-3 text-[13px] text-ink-subtle">All suppliers under {SLOW_MS / 1000} s.</p>
          ) : (
            <ul className="flex flex-col px-2 py-1.5">
              {slow.map((e) => (
                <li key={routeKey(e)} className="flex gap-2.5 rounded-lg px-2 py-2 hover:bg-raised">
                  <span className="grid size-6.5 flex-none place-items-center rounded-lg bg-warn/12 text-warn">
                    <Timer size={14} aria-hidden />
                  </span>
                  <div className="min-w-0">
                    <div className="truncate font-mono text-[12.5px] font-semibold">{opLabel(e)}</div>
                    <div className="font-mono text-[11.5px] text-ink-subtle">
                      {fmt(e.count)} calls in {data.window_minutes} min
                    </div>
                  </div>
                  <div className="ml-auto text-right font-mono text-[13px] font-semibold text-err-text">
                    {formatLatency(e.p95_ms)}
                    <small className="block font-sans text-[10.5px] font-normal text-ink-faint">p95</small>
                  </div>
                </li>
              ))}
            </ul>
          )}
          <Link href="/audit-logs" className="inline-block px-4 pt-2.5 pb-3.5 text-[13px] font-medium text-accent-text hover:underline">
            Open audit log →
          </Link>
        </>
      )}
    </Card>
  );
}

function ProblemRow({ p, code }: { p: TrafficProblem; code: string }) {
  const blocked = p.blocked_at_oblix;
  const explain = PROBLEM_TEXT[p.error_code] ?? "The call failed.";
  return (
    <li className="flex gap-2.5 rounded-lg px-2 py-2 hover:bg-raised" title={blocked ? `${explain} Stopped at OBLIX; the supplier was never called.` : explain}>
      <span className={cn("grid size-6.5 flex-none place-items-center rounded-lg", blocked ? "bg-warn/12 text-warn" : "bg-err/12 text-err-text")}>
        {blocked ? <ShieldAlert size={14} aria-hidden /> : <AlertCircle size={14} strokeWidth={2.2} aria-hidden />}
      </span>
      <div className="min-w-0">
        <div className="truncate font-mono text-[12.5px] font-semibold">{p.error_code}</div>
        <div className="truncate font-mono text-[11.5px] text-ink-subtle">
          {blocked ? `blocked by OBLIX · ${opLabel(p)}` : opLabel(p)} · {code}
        </div>
        <div className="mt-0.5 line-clamp-2 text-[11.5px] text-ink-faint">{explain}</div>
      </div>
      <div className="ml-auto text-right font-mono text-[13px] font-semibold">
        {fmt(p.count)}
        <small className="block font-sans text-[10.5px] font-normal whitespace-nowrap text-ink-faint">{formatRelative(p.last_at)}</small>
      </div>
    </li>
  );
}
