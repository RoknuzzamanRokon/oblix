"use client";

import { ChevronDown, Pause, Play } from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useMemo, useRef, useState, useSyncExternalStore, type ReactNode } from "react";

import { Card } from "@/components/Card";
import { PageHeader } from "@/components/PageHeader";
import { PageFrame, type Crumb } from "@/components/shell/PageFrame";
import { cn } from "@/components/ui/cn";
import { EmptyState, ErrorBanner, Loading } from "@/components/ui/Feedback";
import { Segmented } from "@/components/ui/Segmented";
import { useAuth } from "@/features/auth/AuthProvider";
import { NoAccess } from "@/features/auth/RequirePermission";
import { FlowDiagram, type FlowNode, type FlowPulse } from "@/features/traffic/FlowDiagram";
import {
  ClientsTable,
  KpiStrip,
  LiveRequests,
  MatrixCard,
  ProblemsCard,
  RoutesTable,
  type ClientMeta,
  type LiveFilter,
  type MetaOf,
  type Metric,
} from "@/features/traffic/TrafficPanels";
import { ACCENT, CodeBadge, ERR, OK, clientColor, fmt, formatRate, latTone, opLabel, routeKey, shortRoute } from "@/features/traffic/trafficUi";
import { apiFetch, errorMessage } from "@/lib/api";
import { formatLatency, formatRelative } from "@/lib/format";
import { buildQuery, useApi } from "@/lib/hooks/useApi";
import type { Paginated } from "@/types/api";
import type { Client } from "@/types/registry";
import type { TrafficEvent, TrafficResponse } from "@/types/traffic";

const POLL_MS = 2500;
/** Newest calls kept in the browser for the live list and its filters. */
const FEED_BUFFER = 400;
const PAGE_LIMIT = 200;
const MAX_QUEUE = 30;
const MAX_LEFT = 6;
const MAX_RIGHT = 5;
const WINDOW_ROW_CAP = 20000;

type Env = "" | "production" | "sandbox";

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

export function LiveTraffic() {
  const { can } = useAuth();
  const router = useRouter();
  const params = useSearchParams();
  const allowed = can("clients.read");
  const clients = useApi<Paginated<Client>>(allowed ? "/api/v1/admin/clients?page_size=100" : null);
  const [env, setEnv] = useState<Env>("");
  const raw = params.get("client");
  const scopeId = raw && /^\d+$/.test(raw) ? Number(raw) : null;

  // Colors follow client id order, so a client keeps its color across visits.
  const metas = useMemo(() => {
    const map = new Map<number, ClientMeta>();
    [...(clients.data?.items ?? [])]
      .sort((a, b) => a.id - b.id)
      .forEach((c, i) => map.set(c.id, { id: c.id, code: c.client_code, name: c.client_name, color: clientColor(i) }));
    return map;
  }, [clients.data]);
  const metaOf = useCallback<MetaOf>((id) => metas.get(id) ?? { id, code: `#${id}`, name: "", color: clientColor(id) }, [metas]);
  const scopeMeta = scopeId !== null ? metaOf(scopeId) : null;

  const crumbs: Crumb[] = [
    { label: "Clients", href: "/clients" },
    scopeMeta ? { label: scopeMeta.code, href: `/clients/${scopeMeta.id}`, mono: true } : { label: "All clients" },
    { label: "Live traffic" },
  ];

  if (!allowed) {
    return (
      <PageFrame crumbs={crumbs}>
        <NoAccess />
      </PageFrame>
    );
  }
  if (clients.data && clients.data.items.length === 0) {
    return (
      <PageFrame crumbs={crumbs}>
        <PageHeader title="Live traffic" />
        <EmptyState title="No clients yet">Create a client and issue it a token. Its calls through OBLIX appear here as they happen.</EmptyState>
      </PageFrame>
    );
  }
  if (!clients.data) {
    return (
      <PageFrame crumbs={crumbs}>
        <PageHeader title="Live traffic" />
        {clients.error ? <ErrorBanner message={clients.error} /> : <Loading rows={6} />}
      </PageFrame>
    );
  }

  const list = clients.data.items;
  const scopeSelect = (
    <label className="relative inline-flex items-center">
      <select
        aria-label="Client scope"
        value={scopeId ?? ""}
        onChange={(e) => router.replace(e.target.value ? `/traffic?client=${e.target.value}` : "/traffic")}
        className="h-8 min-w-57.5 cursor-pointer appearance-none rounded-lg border border-line-strong bg-control pr-8 pl-3 text-[13px] font-medium text-ink outline-none hover:border-line-hover focus:border-accent/70"
      >
        <option value="">All clients ({list.length})</option>
        {list.map((c) => (
          <option key={c.id} value={c.id}>
            {c.client_code} · {c.client_name}
          </option>
        ))}
      </select>
      <ChevronDown size={14} className="pointer-events-none absolute right-2.5 text-ink-subtle" aria-hidden />
    </label>
  );

  return (
    <TrafficView
      key={`${scopeId ?? "all"}-${env}`}
      scopeId={scopeId}
      clientCount={list.length}
      env={env}
      metaOf={metaOf}
      crumbs={crumbs}
      onScope={(id) => router.replace(id === null ? "/traffic" : `/traffic?client=${id}`)}
      controls={
        <>
          {scopeSelect}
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
        </>
      }
    />
  );
}

function TrafficView({
  scopeId,
  clientCount,
  env,
  metaOf,
  crumbs,
  onScope,
  controls,
}: {
  scopeId: number | null;
  clientCount: number;
  env: Env;
  metaOf: MetaOf;
  crumbs: Crumb[];
  onScope: (clientId: number | null) => void;
  controls: ReactNode;
}) {
  const all = scopeId === null;
  const reduce = useReducedMotion();
  const [data, setData] = useState<TrafficResponse | null>(null);
  const [feed, setFeed] = useState<TrafficEvent[]>([]);
  const [fresh, setFresh] = useState<Set<number>>(() => new Set());
  const [error, setError] = useState<string | null>(null);
  const [paused, setPaused] = useState(false);
  const [pendingCount, setPendingCount] = useState(0);
  const [filter, setFilter] = useState<LiveFilter | null>(null);
  const [errOnly, setErrOnly] = useState(false);
  const [query, setQuery] = useState("");
  const [metric, setMetric] = useState<Metric>("calls");
  const queue = useRef<FlowPulse[]>([]);
  const lastId = useRef<number | null>(null);
  const pausedRef = useRef(false);
  const pending = useRef<{ data: TrafficResponse | null; events: TrafficEvent[]; count: number }>({ data: null, events: [], count: 0 });
  const reduceRef = useRef(reduce);
  const metaRef = useRef(metaOf);
  const liveRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    reduceRef.current = reduce;
    metaRef.current = metaOf;
  }, [reduce, metaOf]);

  // Poll for new calls; each answer also carries the window aggregates. While paused the
  // answers are held back, so the page stays still and the button can count what is waiting.
  useEffect(() => {
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const toPulse = (e: TrafficEvent): FlowPulse => ({
      id: e.id,
      left: scopeId === null ? `c${e.client_id}` : `t${e.token_id ?? "none"}`,
      right: routeKey(e),
      color: scopeId === null ? metaRef.current(e.client_id).color : ACCENT,
      kind: e.status === "success" ? "ok" : e.blocked_at_oblix ? "blocked" : "failed",
    });

    async function poll() {
      if (cancelled) return;
      if (document.visibilityState === "visible") {
        const after = lastId.current;
        try {
          const res = await apiFetch<TrafficResponse>(
            `/api/v1/admin/traffic${buildQuery({ client_id: scopeId ?? undefined, after_id: after ?? undefined, environment: env, limit: PAGE_LIMIT })}`,
          );
          if (cancelled) return;
          setError(null);
          if (res.latest_id !== null) lastId.current = Math.max(res.latest_id, after ?? 0);
          if (after === null) {
            setData(res);
            setFeed(res.events);
          } else if (pausedRef.current) {
            const p = pending.current;
            p.data = res;
            p.events = [...res.events, ...p.events].slice(0, FEED_BUFFER);
            p.count += res.events.length;
            setPendingCount(p.count);
          } else {
            setData(res);
            if (res.events.length > 0) {
              setFeed((prev) => [...res.events, ...prev].slice(0, FEED_BUFFER));
              setFresh(new Set(res.events.map((e) => e.id)));
              if (!reduceRef.current) {
                const q = queue.current;
                for (let i = res.events.length - 1; i >= 0; i--) q.push(toPulse(res.events[i]));
                if (q.length > MAX_QUEUE) q.splice(0, q.length - MAX_QUEUE);
              }
            }
          }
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
  }, [scopeId, env]);

  function togglePause() {
    const next = !paused;
    pausedRef.current = next;
    setPaused(next);
    queue.current.length = 0;
    if (next) return;
    const p = pending.current;
    if (p.data) setData(p.data);
    if (p.events.length > 0) {
      const held = p.events;
      setFeed((prev) => [...held, ...prev].slice(0, FEED_BUFFER));
      setFresh(new Set(held.map((e) => e.id)));
    }
    pending.current = { data: null, events: [], count: 0 };
    setPendingCount(0);
  }

  function toggleFilter(f: LiveFilter, scroll = false) {
    const same = filter !== null && filter.clientId === f.clientId && filter.supplier === f.supplier && filter.route === f.route;
    setFilter(same ? null : f);
    if (scroll && !same) liveRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  const scope = scopeId !== null ? metaOf(scopeId) : null;
  const win = data?.window_minutes ?? 60;
  const liveTone = error ? "text-warn" : paused ? "text-warn" : "text-ok-text";
  const liveLabel = error ? "Reconnecting" : paused ? "Paused" : "Live";

  // Request flow nodes: clients (or this client's apps) on the left, routes on the right.
  let left: FlowNode[] = [];
  let moreLeft = 0;
  if (data && all) {
    moreLeft = Math.max(0, data.clients.length - MAX_LEFT);
    left = data.clients.slice(0, MAX_LEFT).map((c) => {
      const m = metaOf(c.client_id);
      const top = data.apps.find((a) => a.client_id === c.client_id);
      return {
        key: `c${c.client_id}`,
        title: m.name || m.code,
        color: m.color,
        badge: <IdBadge>{m.code}</IdBadge>,
        meta: top ? top.token_name : "—",
        stat: (
          <>
            <B>{fmt(c.count)}</B> calls · <B>{fmt(c.last_minute)}</B>/min · {formatRelative(c.last_at)}
          </>
        ),
        tooltip: `${m.code} · ${m.name} — click to focus on this client`,
        onClick: () => onScope(c.client_id),
      };
    });
  } else if (data && scope) {
    moreLeft = Math.max(0, data.apps.length - MAX_LEFT);
    left = data.apps.slice(0, MAX_LEFT).map((a) => ({
      key: `t${a.token_id ?? "none"}`,
      title: a.token_name,
      color: scope.color,
      badge: <IdBadge>{scope.code}</IdBadge>,
      meta: a.token_prefix ? `${a.token_prefix}…` : "deleted token",
      stat: (
        <>
          <B>{fmt(a.count)}</B> calls · <B className={a.failed ? "text-err-text" : undefined}>{fmt(a.failed)}</B> failed · {formatRelative(a.last_at)}
        </>
      ),
      tooltip: `${a.token_name} — click to see all clients`,
      onClick: () => onScope(null),
    }));
  }
  const routes = data?.endpoints ?? [];
  const right: FlowNode[] = routes.slice(0, MAX_RIGHT).map((e) => {
    const key = routeKey(e);
    return {
      key,
      title: opLabel(e),
      titleMono: true,
      badge: <CodeBadge code={e.last_http_status} ok={e.last_status === "success"} />,
      meta: shortRoute(e),
      stat: (
        <>
          <B>{fmt(e.count)}</B> calls · p95 <B className={latTone(e.p95_ms)}>{formatLatency(e.p95_ms)}</B> · errors{" "}
          <B className={e.failed ? "text-err-text" : undefined}>{formatRate(e.failed, e.count)}</B>
        </>
      ),
      tooltip: `${shortRoute(e)} — click to filter live requests`,
      selected: filter?.route === key,
      onClick: () => toggleFilter({ clientId: scopeId, supplier: null, route: key, label: scope ? `${scope.code} → ${opLabel(e)}` : opLabel(e) }),
    };
  });

  return (
    <PageFrame
      crumbs={crumbs}
      actions={
        <button
          type="button"
          onClick={togglePause}
          className={cn(
            "inline-flex h-8 items-center gap-1.5 rounded-lg border px-3 text-[13px] font-medium whitespace-nowrap transition-colors",
            paused ? "border-warn/70 bg-warn/12 text-warn hover:bg-warn/20" : "border-line-strong bg-control text-ink hover:bg-overlay",
          )}
        >
          {paused ? <Play size={13} fill="currentColor" aria-hidden /> : <Pause size={13} fill="currentColor" aria-hidden />}
          {paused ? `Resume · ${fmt(pendingCount)} new` : "Pause"}
        </button>
      }
    >
      <div className="flex flex-wrap items-end gap-4">
        <div className="min-w-0">
          <h1 className="text-[26px] leading-tight font-bold tracking-[-0.02em]">Live traffic</h1>
          <div className="mt-1.5 flex flex-wrap items-center gap-x-1.5 text-xs text-ink-subtle">
            <span className={cn("inline-flex items-center gap-1.5 font-semibold", liveTone)} role="status">
              <span className={cn("size-1.75 rounded-full bg-current", !paused && !error && "live-dot")} aria-hidden />
              {liveLabel}
            </span>
            <span>·</span>
            <span>{scope ? `Every OBLIX API call ${scope.code} makes, as it happens` : `Every OBLIX API call from all ${clientCount} clients, as it happens`}</span>
            <span>·</span>
            <span>
              aggregates over the last {win} min
              {data?.summary.truncated ? ` (newest ${fmt(WINDOW_ROW_CAP)} calls)` : ""}
            </span>
          </div>
        </div>
        <div className="ml-auto flex flex-wrap items-center gap-2.5">{controls}</div>
      </div>

      {error ? <ErrorBanner message={`Could not refresh: ${error}`} /> : null}

      <KpiStrip data={data} all={all} scopeCode={scope?.code ?? null} metaOf={metaOf} />

      <Card
        flush
        title="Request flow"
        meta="Consuming app → OBLIX (token, scope, connection, credentials) → supplier"
        action={
          <span className="hidden gap-3.5 text-[11.5px] text-ink-subtle sm:flex">
            <Legend color={ACCENT} label="In flight" />
            <Legend color={OK} label="Success" />
            <Legend color={ERR} label="Failed or blocked" />
          </span>
        }
      >
        {!data ? (
          <Loading rows={4} />
        ) : left.length === 0 ? (
          <EmptyState title="No calls in this window">
            {scope ? `Calls made with ${scope.code}'s tokens` : "Calls made with any client token"} appear here within a few seconds. Try{" "}
            <span className="font-mono text-ink-soft">GET /api/v1/client/connections</span> with a client token.
          </EmptyState>
        ) : (
          <FlowDiagram
            left={left}
            right={right}
            moreLeft={moreLeft}
            moreRight={Math.max(0, routes.length - MAX_RIGHT)}
            envLabel={env === "production" ? "Production" : env === "sandbox" ? "Sandbox" : "All environments"}
            queue={queue}
            pollMs={POLL_MS}
            paused={paused}
            reduceMotion={reduce}
          />
        )}
      </Card>

      {data && all ? (
        <>
          <ClientsTable data={data} metaOf={metaOf} onPick={(id) => onScope(id)} />
          <MatrixCard
            data={data}
            metaOf={metaOf}
            metric={metric}
            onMetric={setMetric}
            filter={filter}
            onCell={(clientId, supplier) => toggleFilter({ clientId, supplier, route: null, label: `${metaOf(clientId).code} → ${supplier}` }, true)}
          />
        </>
      ) : null}
      {data && scope ? (
        <RoutesTable
          data={data}
          clientLabel={scope.code}
          filter={filter}
          onPick={(e) => toggleFilter({ clientId: scope.id, supplier: null, route: routeKey(e), label: opLabel(e) }, true)}
        />
      ) : null}

      <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1fr)_340px]">
        <div ref={liveRef} className="min-w-0 scroll-mt-4">
          <LiveRequests
            events={feed}
            loading={!data}
            all={all}
            metaOf={metaOf}
            filter={filter}
            onClearFilter={() => setFilter(null)}
            errOnly={errOnly}
            onErrOnly={setErrOnly}
            query={query}
            onQuery={setQuery}
            fresh={fresh}
          />
        </div>
        <ProblemsCard data={data} metaOf={metaOf} />
      </div>
    </PageFrame>
  );
}

function B({ children, className }: { children: ReactNode; className?: string }) {
  return <b className={cn("font-mono text-[11.5px] font-medium", className ?? "text-ink")}>{children}</b>;
}

function IdBadge({ children }: { children: ReactNode }) {
  return <span className="rounded-md bg-overlay px-1.5 py-px font-mono text-[11px] font-medium text-ink-subtle">{children}</span>;
}

function Legend({ color, label }: { color: string; label: string }) {
  return (
    <span className="inline-flex items-center gap-1.5">
      <span className="size-1.75 rounded-full" style={{ background: color }} aria-hidden />
      {label}
    </span>
  );
}
