import { cn } from "@/components/ui/cn";
import type { TrafficEvent } from "@/types/traffic";

/** Categorical colors for clients; a client keeps its color for as long as the client list order holds. */
const CLIENT_COLORS = ["#7c83ff", "#14b8a6", "#f59e0b", "#ec4899", "#0ea5e9", "#a855f7", "#f97316", "#84cc16"];

export const ACCENT = "var(--color-accent)";
export const OK = "var(--color-ok)";
export const ERR = "var(--color-err)";
export const WARN = "var(--color-warn)";

/** Latency target the page grades against. */
export const SLOW_MS = 10_000;

export function clientColor(index: number): string {
  return CLIENT_COLORS[((index % CLIENT_COLORS.length) + CLIENT_COLORS.length) % CLIENT_COLORS.length];
}

export const PROBLEM_TEXT: Record<string, string> = {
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

export function opLabel(e: { supplier_slug: string | null; operation: string }): string {
  return e.supplier_slug ? `${e.supplier_slug}/${e.operation}` : e.operation;
}

export function routeKey(e: { method: string; endpoint: string }): string {
  return `${e.method} ${e.endpoint}`;
}

/** "POST /connections/acme/availability" without the /api/v1 prefix. */
export function shortRoute(e: { method: string; endpoint: string }): string {
  return `${e.method} ${e.endpoint.replace(/^\/api\/v1/, "")}`;
}

export function latTone(ms: number | null | undefined): string {
  if (ms === null || ms === undefined) return "text-ink-subtle";
  return ms < 5000 ? "text-ok-text" : ms < SLOW_MS ? "text-warn" : "text-err-text";
}

export function latColor(ms: number): string {
  return ms < 5000 ? OK : ms < SLOW_MS ? WARN : ERR;
}

export function successTone(pct: number): string {
  return pct >= 99.5 ? "text-ok-text" : pct >= 98 ? "text-warn" : "text-err-text";
}

export function successColor(pct: number): string {
  return pct >= 99.5 ? OK : pct >= 98 ? WARN : ERR;
}

export function formatPct(pct: number): string {
  return pct === 100 ? "100.0%" : `${pct.toFixed(2)}%`;
}

export function formatRate(failed: number, count: number): string {
  if (!count || !failed) return "0%";
  const rate = (failed / count) * 100;
  return rate < 0.1 ? "<0.1%" : `${rate.toFixed(1)}%`;
}

export const fmt = (n: number) => n.toLocaleString("en-US");

type ResultLike = Pick<TrafficEvent, "status" | "http_status" | "error_code" | "blocked_at_oblix">;

export function resultLabel(e: ResultLike): string {
  if (e.status === "success") return `${e.http_status} OK`;
  if (e.blocked_at_oblix) return `${e.http_status} Blocked`;
  if (e.error_code === "SUPPLIER_TIMEOUT") return `${e.http_status} Timeout`;
  if (e.http_status === 429) return `${e.http_status} Limited`;
  return `${e.http_status} Failed`;
}

export function ResultBadge({ e }: { e: ResultLike }) {
  const title = e.error_code ? `${e.error_code}${PROBLEM_TEXT[e.error_code] ? ` · ${PROBLEM_TEXT[e.error_code]}` : ""}` : undefined;
  return (
    <span
      title={title}
      className={cn(
        "inline-flex items-center rounded-md px-[7px] py-px font-mono text-[11px] font-medium whitespace-nowrap",
        e.status === "success" ? "bg-ok/12 text-ok-text" : e.blocked_at_oblix ? "bg-warn/12 text-warn" : "bg-err/12 text-err-text",
      )}
    >
      {resultLabel(e)}
    </span>
  );
}

export function CodeBadge({ code, ok }: { code: number; ok: boolean }) {
  return (
    <span className={cn("rounded-md px-1.5 py-px font-mono text-[11px] font-medium", ok ? "bg-ok/12 text-ok-text" : "bg-err/12 text-err-text")}>
      {code}
    </span>
  );
}

export function ColorDot({ color, className }: { color: string; className?: string }) {
  return <span className={cn("inline-block size-2 flex-none rounded-full", className)} style={{ background: color }} aria-hidden />;
}

export function ClientTag({ code, name, color }: { code: string; name?: string; color: string }) {
  return (
    <span className="flex min-w-0 items-center gap-2">
      <ColorDot color={color} />
      <span className="font-mono text-xs font-semibold text-ink">{code}</span>
      {name ? <span className="truncate text-xs text-ink-subtle">{name}</span> : null}
    </span>
  );
}

/** Count, a share bar and the percentage of the total. */
export function ShareBar({ count, total, color }: { count: number; total: number; color: string }) {
  const share = total ? (count / total) * 100 : 0;
  return (
    <div className="flex items-center gap-2">
      <span className="min-w-[52px] font-mono text-xs text-ink">{fmt(count)}</span>
      <div className="h-1.5 min-w-[60px] flex-1 overflow-hidden rounded bg-line">
        <i className="block h-full rounded" style={{ width: `${share}%`, background: color }} />
      </div>
      <span className="min-w-[44px] text-right font-mono text-xs text-ink-subtle">{share.toFixed(1)}%</span>
    </div>
  );
}

export function Spark({ values, color }: { values: number[]; color: string }) {
  const w = 110;
  const h = 24;
  if (values.length < 2) return <svg width={w} height={h} aria-hidden />;
  const max = Math.max(1, ...values);
  const pts = values.map((v, i) => `${((i / (values.length - 1)) * w).toFixed(1)},${(h - 2 - (v / max) * (h - 4)).toFixed(1)}`).join(" ");
  return (
    <svg width={w} height={h} viewBox={`0 0 ${w} ${h}`} className="block" aria-hidden>
      <polyline points={`0,${h} ${pts} ${w},${h}`} fill={color} opacity={0.12} stroke="none" />
      <polyline points={pts} fill="none" stroke={color} strokeWidth={1.5} strokeLinejoin="round" />
    </svg>
  );
}
