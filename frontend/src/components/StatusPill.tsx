import type { ReactNode } from "react";

import { cn } from "@/components/ui/cn";

export type Tone = "ok" | "warn" | "error" | "neutral" | "quiet" | "accent" | "prod";

const TONES: Record<Tone, string> = {
  ok: "bg-ok/12 text-ok-text",
  warn: "bg-warn/12 text-warn",
  error: "bg-err/12 text-err-text",
  neutral: "bg-overlay text-ink-muted",
  quiet: "bg-overlay text-ink-subtle",
  accent: "bg-accent-tint text-accent-text",
  prod: "bg-prod/12 text-prod-text",
};

const STATUS_TONES: Record<string, Tone> = {
  active: "ok",
  success: "ok",
  ok: "ok",
  ready: "ok",
  testing: "warn",
  suspended: "warn",
  expiring: "warn",
  disabled: "error",
  revoked: "error",
  expired: "error",
  failed: "error",
};

export function statusTone(status: string): Tone {
  return STATUS_TONES[status] ?? "neutral";
}

export function StatusPill({ tone, children, dot = true, className }: { tone: Tone; children: ReactNode; dot?: boolean; className?: string }) {
  return (
    <span className={cn("inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-xs whitespace-nowrap", TONES[tone], className)}>
      {dot ? <span className="size-1.5 rounded-full bg-current" aria-hidden /> : null}
      {children}
    </span>
  );
}

export function Badge({ tone = "neutral", children }: { tone?: Tone; children: ReactNode }) {
  return (
    <StatusPill tone={tone} dot={false}>
      {children}
    </StatusPill>
  );
}

export function Status({ value }: { value: string }) {
  return <StatusPill tone={statusTone(value)}>{value.charAt(0).toUpperCase() + value.slice(1)}</StatusPill>;
}

export function EnvBadge({ env }: { env: string }) {
  return env === "production" ? <Badge tone="prod">Production</Badge> : <Badge tone="quiet">Sandbox</Badge>;
}

export function Chips({ items }: { items: string[] }) {
  return (
    <span className="inline-flex flex-wrap gap-1">
      {items.map((i) => (
        <span key={i} className="rounded border border-line-field bg-[#16171a] px-1.5 font-mono text-[11px] text-ink-subtle">
          {i}
        </span>
      ))}
    </span>
  );
}

export function Dot({ tone }: { tone: "ok" | "error" | "warn" | "neutral" }) {
  const color = { ok: "bg-ok", error: "bg-err", warn: "bg-warn", neutral: "bg-ink-faint" }[tone];
  return <span className={cn("inline-block size-[7px] shrink-0 rounded-full", color)} aria-hidden />;
}
