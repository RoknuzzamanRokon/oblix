"use client";

import { AlertCircle, ChevronDown, Pause, Play } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useRef, useState, useSyncExternalStore } from "react";

import { Card } from "@/components/Card";
import { PageHeader } from "@/components/PageHeader";
import { PageFrame } from "@/components/shell/PageFrame";
import { LogoMark } from "@/components/shell/Logo";
import { Button } from "@/components/ui/Button";
import { cn } from "@/components/ui/cn";
import { EmptyState, ErrorBanner, Loading } from "@/components/ui/Feedback";
import { Segmented } from "@/components/ui/Segmented";
import { Table, Td, Th } from "@/components/ui/Table";
import { useAuth } from "@/features/auth/AuthProvider";
import { NoAccess } from "@/features/auth/RequirePermission";
import { apiFetch, errorMessage } from "@/lib/api";
import { formatClock, formatLatency, formatRelative } from "@/lib/format";
import { buildQuery, useApi } from "@/lib/hooks/useApi";
import type { Paginated } from "@/types/api";
import type { Client } from "@/types/registry";
import type { TrafficEndpoint, TrafficEvent, TrafficResponse } from "@/types/traffic";

const POLL_MS = 2500;
const FLIGHT_MS = 1600;
const FLASH_MS = 700;
const FEED_SIZE = 20;
const MAX_APPS = 4;
const MAX_ENDPOINTS = 5;
const ACCENT = "var(--color-accent)";
const OK = "var(--color-ok)";
const ERR = "var(--color-err)";

type Env = "" | "production" | "sandbox";
type Pulse = { key: number; app: string; ep: string; start: number; ok: boolean; blocked: boolean };

const appKey = (tokenId: number | null) => String(tokenId ?? "none");
const epKey = (e: Pick<TrafficEndpoint, "method" | "endpoint" | "environment">) => `${e.method} ${e.endpoint} ${e.environment}`;

function subscribeMotion(cb: () => void) {
  const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
  mq.addEventListener("change", cb);
  return () => mq.removeEventListener("change", cb);
}
function useReducedMotion(): boolean {
  return useSyncExternalStore(
    subscribeMotion,
    () => window.matchMedia("(prefers-reduced-motion: reduce)").matches,
    () => false,
  );
}

const PROBLEM_TEXT: Record<string, string> = {
  INSUFFICIENT_SCOPE: "The token lacks the scope for this operation.",
  SUPPLIER_AUTH_FAILED: "The supplier rejected this connection's credentials. Check them on the connection page.",
  SUPPLIER_TIMEOUT: "The supplier did not answer within the connection timeout.",
  SUPPLIER_API_ERROR: "The supplier returned an error. Its response body is not stored.",
  SUPPLIER_RESPONSE_TOO_LARGE:
    "The supplier answered, but the answer was larger than OBLIX accepts (OBLIX_SUPPLIER_MAX_RESPONSE_BYTES). Ask for fewer hotels per request.",
  SUPPLIER_NOT_FOUND: "No supplier with this slug exists.",
  SUPPLIER_DISABLED: "The supplier is disabled in OBLIX.",
  SUPPLIER_ACCESS_DENIED: "This client has no connection to the supplier.",
  SUPPLIER_CONNECTION_NOT_CONFIGURED: "No usable connection for this supplier in this environment.",
  SUPPLIER_CONNECTION_DISABLED: "The connection is disabled.",
  OPERATION_NOT_SUPPORTED: "The supplier or adapter does not support this operation.",
  CREDENTIAL_CONFIGURATION_ERROR: "Required credentials are missing on the connection.",
  ENDPOINT_CONFIGURATION_ERROR: "The connection's endpoint or base URL is not usable.",
  VALIDATION_ERROR: "The request body was rejected.",
};

function resultTone(e: { status: string; http_status: number; error_code: string | null; blocked_at_oblix: boolean }) {
  if (e.status === "success") return "bg-ok/12 text-ok-text";
  if (e.blocked_at_oblix || e.error_code === "SUPPLIER_TIMEOUT" || e.http_status < 500) return "bg-err/12 text-err-text";
  return "bg-warn/12 text-warn";
}

function resultLabel(e: { status: string; http_status: number; error_code: string | null }) {
  return e.status === "success" ? `${e.http_status} OK` : `${e.http_status} ${e.error_code ?? "ERROR"}`;
}

function opLabel(e: { supplier_slug: string | null; operation: string }) {
  return e.supplier_slug ? `${e.supplier_slug}/${e.operation}` : e.operation;
}

export function LiveTraffic() {
  const { can } = useAuth();
  const router = useRouter();
  const params = useSearchParams();
  const allowed = can("clients.read");
  const clients = useApi<Paginated<Client>>(allowed ? "/api/v1/admin/clients?page_size=100" : null);
  const [env, setEnv] = useState<Env>("");
  const fromUrl = params.get("client");
  const clientId = fromUrl ?? (clients.data?.items[0] ? String(clients.data.items[0].id) : null);
  const client = clients.data?.items.find((c) => String(c.id) === clientId) ?? null;

  const crumbs = client
    ? [
        { label: "Clients", href: "/clients" },
        { label: client.client_code, href: `/clients/${client.id}`, mono: true },
        { label: "Live traffic" },
      ]
    : [{ label: "Live traffic" }];

  if (!allowed) {
    return (
      <PageFrame crumbs={crumbs}>
        <NoAccess />
      </PageFrame>
    );
  }

  const picker = (
    <div className="flex flex-wrap items-center gap-2">
      <label className="relative inline-flex items-center gap-2 rounded-lg border border-line-strong bg-surface px-2.5 py-1.5 text-[13px] hover:border-line-hover">
        <span className="font-mono text-ink">{client?.client_code ?? "Select client"}</span>
        {client ? <span className="max-w-48 truncate text-ink-subtle">{client.client_name}</span> : null}
        <ChevronDown size={14} className="text-ink-subtle" aria-hidden />
        <select
          aria-label="Client"
          className="absolute inset-0 cursor-pointer opacity-0"
          value={clientId ?? ""}
          onChange={(e) => router.replace(`/traffic?client=${e.target.value}`)}
        >
          {(clients.data?.items ?? []).map((c) => (
            <option key={c.id} value={c.id}>
              {c.client_code} · {c.client_name}
            </option>
          ))}
        </select>
      </label>
      <Segmented<Env>
        label="Environment"
        value={env}
        onChange={setEnv}
        options={[
          { value: "", label: "All" },
          { value: "production", label: "Production" },
          { value: "sandbox", label: "Sandbox" },
        ]}
      />
    </div>
  );

  if (clients.data && clients.data.items.length === 0) {
    return (
      <PageFrame crumbs={crumbs}>
        <PageHeader title="Live traffic" />
        <EmptyState title="No clients yet">Create a client and issue it a token. Its calls through OBLIX appear here as they happen.</EmptyState>
      </PageFrame>
    );
  }
  if (!clientId || !client) {
    return (
      <PageFrame crumbs={crumbs}>
        <PageHeader title="Live traffic" />
        {clients.error ? <ErrorBanner message={clients.error} /> : <Loading rows={6} />}
      </PageFrame>
    );
  }
  return <TrafficView key={`${clientId}-${env}`} client={client} env={env} crumbs={crumbs} picker={picker} />;
}

function TrafficView({
  client,
  env,
  crumbs,
  picker,
}: {
  client: Client;
  env: Env;
  crumbs: { label: string; href?: string; mono?: boolean }[];
  picker: React.ReactNode;
}) {
  const reduce = useReducedMotion();
  const [data, setData] = useState<TrafficResponse | null>(null);
  const [feed, setFeed] = useState<TrafficEvent[]>([]);
  const [baseline, setBaseline] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [paused, setPaused] = useState(false);
  const [anim, setAnim] = useState<{ now: number; pulses: Pulse[] }>({ now: 0, pulses: [] });
  const lastId = useRef<number | null>(null);
  const pausedRef = useRef(false);
  const reduceRef = useRef(reduce);

  useEffect(() => {
    reduceRef.current = reduce;
  }, [reduce]);

  // Poll for new calls. Each response also carries the window aggregates.
  useEffect(() => {
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | undefined;

    async function poll() {
      if (cancelled) return;
      if (!pausedRef.current && document.visibilityState === "visible") {
        const after = lastId.current;
        try {
          const res = await apiFetch<TrafficResponse>(
            `/api/v1/admin/clients/${client.id}/traffic${buildQuery({ after_id: after ?? undefined, environment: env, limit: after === null ? FEED_SIZE : 100 })}`,
          );
          if (cancelled) return;
          setData(res);
          setError(null);
          if (after === null) {
            setFeed(res.events);
            setBaseline(res.latest_id ?? 0);
          } else if (res.events.length > 0) {
            setFeed((prev) => [...res.events, ...prev].slice(0, FEED_SIZE));
            if (!reduceRef.current) {
              const oldestFirst = [...res.events].reverse();
              const step = Math.min(260, POLL_MS / oldestFirst.length);
              const t0 = performance.now();
              const pulses = oldestFirst.slice(-14).map((e, i) => ({
                key: e.id,
                app: appKey(e.token_id),
                ep: epKey(e),
                start: t0 + i * step,
                ok: e.status === "success",
                blocked: e.blocked_at_oblix,
              }));
              setAnim((a) => ({ now: a.now, pulses: [...a.pulses, ...pulses] }));
            }
          }
          if (res.latest_id !== null) lastId.current = Math.max(res.latest_id, after ?? 0);
        } catch (err) {
          if (!cancelled) setError(errorMessage(err));
        }
      }
      timer = setTimeout(() => void poll(), POLL_MS);
    }

    void poll();
    return () => {
      cancelled = true;
      if (timer) clearTimeout(timer);
    };
  }, [client.id, env]);

  // Animation clock: only re-renders while pulses are in flight.
  useEffect(() => {
    let raf = 0;
    const loop = (t: number) => {
      setAnim((a) => {
        if (a.pulses.length === 0) return a;
        return { now: t, pulses: a.pulses.filter((p) => t - p.start < FLIGHT_MS + FLASH_MS) };
      });
      raf = requestAnimationFrame(loop);
    };
    raf = requestAnimationFrame(loop);
    return () => cancelAnimationFrame(raf);
  }, []);

  function togglePause() {
    const next = !paused;
    pausedRef.current = next;
    setPaused(next);
    if (next) setAnim((a) => ({ now: a.now, pulses: [] }));
  }

  const now = anim.now;
  const progress = (p: Pulse) => (now - p.start) / FLIGHT_MS;
  const apps = (data?.apps ?? []).slice(0, MAX_APPS);
  const eps = (data?.endpoints ?? []).slice(0, MAX_ENDPOINTS);
  const hubBlocked = anim.pulses.find((p) => p.blocked && progress(p) >= 0.45 && progress(p) < 1.3);
  const lastMinute = data?.summary.per_minute.at(-1) ?? 0;
  const liveTone = error ? "text-warn" : paused ? "text-ink-subtle" : "text-ok";
  const liveLabel = error ? "Reconnecting" : paused ? "Paused" : "Live";
  const blockedEvent = hubBlocked ? feed.find((e) => e.id === hubBlocked.key) : undefined;

  return (
    <PageFrame
      crumbs={crumbs}
      actions={
        <Button icon={paused ? Play : Pause} onClick={togglePause}>
          {paused ? "Resume" : "Pause"}
        </Button>
      }
    >
      <div className="flex flex-wrap items-end gap-x-6 gap-y-4">
        <div className="flex min-w-0 flex-col gap-2">
          <h1 className="text-[26px] leading-tight font-semibold tracking-[-0.02em]">Live traffic</h1>
          <div className="flex flex-wrap items-center gap-2 text-xs text-ink-subtle">
            <span className={cn("inline-flex items-center gap-2", liveTone)} role="status">
              <span className={cn("size-2 rounded-full bg-current", !paused && !error && "live-dot")} aria-hidden />
              {liveLabel}
            </span>
            <span>
              Every OBLIX API call {client.client_code} makes, as it happens · aggregates over the last {data?.window_minutes ?? 60} min
            </span>
          </div>
        </div>
        <div className="ml-auto">{picker}</div>
      </div>

      {error ? <ErrorBanner message={`Could not refresh: ${error}`} /> : null}

      <section aria-label="Summary" className="grid grid-cols-2 gap-px overflow-hidden rounded-xl border border-line bg-line md:grid-cols-[repeat(4,1fr)_1.6fr]">
        <Stat label="Calls in the last minute" value={data ? String(lastMinute) : "…"} />
        <Stat label="Success" value={data?.summary.success_rate != null ? `${(data.summary.success_rate * 100).toFixed(1)}%` : "—"} />
        <Stat label="p95 latency" value={formatLatency(data?.summary.p95_ms)} />
        <Stat label="Errors" value={data ? String(data.summary.failed) : "…"} tone={data?.summary.failed ? "text-err-text" : undefined} />
        <div className="col-span-2 flex flex-col gap-1.5 bg-surface px-[18px] py-3.5 md:col-span-1">
          <span className="text-xs text-ink-subtle">Calls per minute</span>
          <Sparkline values={data?.summary.per_minute ?? []} failed={data?.summary.failed_per_minute ?? []} />
        </div>
      </section>

      <Card
        flush
        title="Request flow"
        meta="Consuming app → OBLIX (token, scope, connection, credentials) → supplier"
        action={
          <span className="hidden gap-3.5 text-xs text-ink-subtle sm:flex">
            <Legend color={ACCENT} label="In flight" />
            <Legend color={OK} label="Success" />
            <Legend color={ERR} label="Failed or blocked" />
          </span>
        }
      >
        {!data ? (
          <Loading rows={4} />
        ) : apps.length === 0 ? (
          <EmptyState title="No calls in this window">
            Calls made with {client.client_code}&apos;s tokens appear here within a few seconds. Try{" "}
            <span className="font-mono text-ink-soft">GET /api/v1/client/connections</span> with one of its tokens.
          </EmptyState>
        ) : (
          <div className="overflow-x-auto">
            <div className="flex min-w-[940px] items-center px-5 py-6">
              <div className="flex flex-1 flex-col gap-3.5">
                {apps.map((a) => {
                  const key = appKey(a.token_id);
                  const dots = anim.pulses
                    .filter((p) => p.app === key)
                    .map((p) => ({ p, pr: progress(p) }))
                    .filter(({ p, pr }) => pr >= 0 && (p.blocked ? pr < 1.1 : pr < 0.45));
                  return (
                    <div key={key} className="flex h-16 items-center">
                      <div className="flex w-[220px] flex-none flex-col gap-0.5 rounded-[10px] border border-line-field bg-raised px-3 py-2.5">
                        <span className="truncate text-[13px] text-ink">{a.token_name}</span>
                        <span className="truncate font-mono text-[11px] text-ink-subtle">{a.token_prefix ? `${a.token_prefix}…` : "—"}</span>
                        <span className="text-[11px] text-ink-subtle">
                          <span className="font-mono text-ink-muted">{a.count}</span> calls · last {formatRelative(a.last_at)}
                        </span>
                      </div>
                      <Lane active={dots.length > 0}>
                        {dots.map(({ p, pr }) => (
                          <Dot
                            key={p.key}
                            left={p.blocked ? Math.min(pr / 0.45, 1) : pr / 0.45}
                            color={p.blocked && pr > 0.4 ? ERR : ACCENT}
                          />
                        ))}
                      </Lane>
                    </div>
                  );
                })}
              </div>

              <div
                className={cn(
                  "flex w-[170px] flex-none self-stretch flex-col items-center justify-center gap-2.5 rounded-xl border bg-hub px-3.5 py-4 text-center transition-colors duration-300",
                  hubBlocked ? "border-err/85" : "border-accent/50",
                )}
              >
                <LogoMark size={34} />
                <span className="text-[13px] font-semibold tracking-[0.14em]">OBLIX</span>
                <span className="text-[11px] leading-relaxed text-ink-subtle">
                  verify token
                  <br />
                  check scope
                  <br />
                  decrypt credentials
                  <br />
                  call supplier
                </span>
                <span className={cn("text-[11px]", hubBlocked ? "text-err-text" : "text-ink-subtle")} aria-live="polite">
                  {hubBlocked ? `Blocked: ${blockedEvent?.error_code ?? "refused"}` : env ? `${env} only` : "All environments"}
                </span>
              </div>

              <div className="flex flex-[1.15] flex-col gap-2.5">
                {eps.map((e) => {
                  const key = epKey(e);
                  const mine = anim.pulses.filter((p) => p.ep === key && !p.blocked).map((p) => ({ p, pr: progress(p) }));
                  const dots = mine.filter(({ pr }) => pr >= 0.45 && pr < 1);
                  const flash = mine.find(({ pr }) => pr >= 1 && pr < 1 + FLASH_MS / FLIGHT_MS);
                  const errRate = e.count ? (e.failed / e.count) * 100 : 0;
                  return (
                    <div key={key} className="flex h-[60px] items-center">
                      <Lane active={dots.length > 0}>
                        {dots.map(({ p, pr }) => (
                          <Dot key={p.key} left={(pr - 0.45) / 0.55} color={pr > 0.85 ? (p.ok ? OK : ERR) : ACCENT} />
                        ))}
                      </Lane>
                      <div
                        className={cn(
                          "flex w-[260px] flex-none flex-col gap-[3px] rounded-[10px] border bg-raised px-3 py-2 transition-colors duration-200",
                          flash ? (flash.p.ok ? "border-ok/75" : "border-err/85") : "border-line-field",
                        )}
                      >
                        <div className="flex items-center gap-2">
                          <span className="truncate font-mono text-[13px] text-ink">{opLabel(e)}</span>
                          <span className={cn("ml-auto rounded-full px-1.5 font-mono text-[11px]", resultTone({ ...e, status: e.last_status, http_status: e.last_http_status, error_code: e.last_error_code, blocked_at_oblix: false }))}>
                            {e.last_http_status}
                          </span>
                        </div>
                        <span className="truncate font-mono text-[11px] text-ink-subtle" title={`${e.method} ${e.endpoint}`}>
                          {e.method} {e.endpoint.replace(/^\/api\/v1/, "")}
                        </span>
                        <span className="text-[11px] text-ink-subtle">
                          <span className="font-mono text-ink-muted">{e.count}</span> calls · p95 <span className="font-mono text-ink-muted">{formatLatency(e.p95_ms)}</span> · errors{" "}
                          <span className={cn("font-mono", e.failed ? "text-err-text" : "text-ink-muted")}>{errRate.toFixed(errRate && errRate < 10 ? 1 : 0)}%</span>
                        </span>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          </div>
        )}
      </Card>

      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,2fr)_minmax(280px,1fr)]">
        <Card flush title="Live requests" meta="Newest first · payloads and credentials are never stored">
          {!data ? (
            <Loading rows={6} />
          ) : feed.length === 0 ? (
            <p className="px-5 pb-5 text-sm text-ink-subtle">No calls yet.</p>
          ) : (
            <Table
              head={
                <tr>
                  <Th>Time</Th>
                  <Th>App</Th>
                  <Th>Operation</Th>
                  <Th>Result</Th>
                  <Th className="text-right">Latency</Th>
                  <Th>Request ID</Th>
                </tr>
              }
            >
              {feed.map((e) => (
                <tr key={e.id} className={cn("border-t border-line-soft hover:bg-raised", baseline !== null && e.id > baseline && "row-in")}>
                  <Td className="font-mono text-xs whitespace-nowrap text-ink-subtle">{formatClock(e.created_at)}</Td>
                  <Td className="max-w-48 truncate whitespace-nowrap">{e.token_name ?? "—"}</Td>
                  <Td className="font-mono text-xs whitespace-nowrap">{opLabel(e)}</Td>
                  <Td>
                    <span className={cn("rounded-full px-[7px] py-px font-mono text-[11px] whitespace-nowrap", resultTone(e))}>{resultLabel(e)}</span>
                  </Td>
                  <Td className="text-right font-mono text-xs text-ink-muted">{formatLatency(e.latency_ms)}</Td>
                  <Td className="font-mono text-xs text-ink-subtle">{e.request_id ? `${e.request_id.slice(0, 12)}…` : "—"}</Td>
                </tr>
              ))}
            </Table>
          )}
        </Card>

        <Card title="Problems" meta={data ? `last ${data.window_minutes} min` : undefined}>
          {!data ? (
            <Loading rows={3} />
          ) : data.problems.length === 0 ? (
            <p className="text-sm text-ink-subtle">No failed calls in this window.</p>
          ) : (
            <ul className="flex flex-col text-[13px]">
              {data.problems.slice(0, 6).map((p) => (
                <li key={`${p.error_code}-${p.operation}-${p.supplier_slug}`} className="flex gap-2.5 border-t border-line-soft py-2.5 first:border-t-0 first:pt-0">
                  <AlertCircle size={16} strokeWidth={2.2} className={cn("mt-0.5 shrink-0", p.blocked_at_oblix || p.error_code === "SUPPLIER_TIMEOUT" ? "text-err-text" : "text-warn")} aria-hidden />
                  <div className="flex min-w-0 flex-1 flex-col gap-0.5">
                    <span>
                      <span className="font-mono">{p.error_code}</span> on <span className="font-mono">{opLabel(p)}</span>
                    </span>
                    <span className="text-xs text-ink-subtle">
                      {PROBLEM_TEXT[p.error_code] ?? "The call failed."}{" "}
                      {p.blocked_at_oblix ? "Stopped at OBLIX; the supplier was never called." : null} Last {formatRelative(p.last_at)}.
                    </span>
                  </div>
                  <span className="font-mono text-ink-muted">{p.count}</span>
                </li>
              ))}
            </ul>
          )}
          <Link href={`/audit-logs`} className="mt-3 inline-block text-[13px] text-accent-text hover:underline">
            Open audit log
          </Link>
        </Card>
      </div>
    </PageFrame>
  );
}

function Stat({ label, value, tone }: { label: string; value: string; tone?: string }) {
  return (
    <div className="flex flex-col gap-0.5 bg-surface px-[18px] py-3.5">
      <span className="text-xs text-ink-subtle">{label}</span>
      <span className={cn("font-mono text-xl font-medium tabular", tone)}>{value}</span>
    </div>
  );
}

function Legend({ color, label }: { color: string; label: string }) {
  return (
    <span className="inline-flex items-center gap-1.5">
      <span className="size-2 rounded-full" style={{ background: color }} aria-hidden />
      {label}
    </span>
  );
}

function Lane({ active, children }: { active: boolean; children: React.ReactNode }) {
  return (
    <div className="relative h-0.5 flex-1 transition-colors duration-300" style={{ background: active ? "color-mix(in srgb, var(--color-accent) 45%, transparent)" : "var(--color-line-field)" }} aria-hidden>
      {children}
    </div>
  );
}

function Dot({ left, color }: { left: number; color: string }) {
  return (
    <span
      className="absolute top-1/2 -mt-1 -ml-1 size-2 rounded-full"
      style={{ left: `${(Math.max(0, Math.min(1, left)) * 100).toFixed(1)}%`, background: color, boxShadow: `0 0 10px ${color}` }}
    />
  );
}

function Sparkline({ values, failed }: { values: number[]; failed: number[] }) {
  const max = Math.max(1, ...values);
  if (values.length === 0) return <div className="h-7" />;
  return (
    <div className="flex h-7 items-end gap-px" role="img" aria-label={`${values.reduce((a, b) => a + b, 0)} calls in the window`}>
      {values.map((v, i) => {
        const h = v ? Math.max(2, (v / max) * 28) : 1;
        const bad = failed[i] ?? 0;
        return (
          <span key={i} className="flex flex-1 flex-col justify-end overflow-hidden rounded-[1px]" style={{ height: h }}>
            {bad ? <span className="bg-err" style={{ height: `${(bad / v) * 100}%` }} /> : null}
            <span className={cn("flex-1", v ? "bg-accent/70" : "bg-line-strong")} />
          </span>
        );
      })}
    </div>
  );
}
