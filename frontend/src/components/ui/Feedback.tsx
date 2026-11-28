import { AlertCircle, CheckCircle2 } from "lucide-react";
import type { ReactNode } from "react";

export function ErrorBanner({ message }: { message: string | null }) {
  if (!message) return null;
  return (
    <p role="alert" className="flex items-start gap-2 rounded-lg border border-err/25 bg-err/10 px-3 py-2 text-[13px] text-err-text">
      <AlertCircle size={15} className="mt-0.5 shrink-0" aria-hidden />
      {message}
    </p>
  );
}

export function SuccessBanner({ message }: { message: string | null }) {
  if (!message) return null;
  return (
    <p role="status" className="flex items-start gap-2 rounded-lg border border-ok/25 bg-ok/10 px-3 py-2 text-[13px] text-ok-text">
      <CheckCircle2 size={15} className="mt-0.5 shrink-0" aria-hidden />
      {message}
    </p>
  );
}

/** Skeleton rows instead of a spinner. */
export function Loading({ rows = 4, label = "Loading" }: { rows?: number; label?: string }) {
  return (
    <div role="status" aria-label={label} className="flex flex-col gap-2 p-5">
      {Array.from({ length: rows }, (_, i) => (
        <div key={i} className="h-4 animate-pulse rounded bg-raised" style={{ width: `${90 - i * 12}%` }} />
      ))}
    </div>
  );
}

export function EmptyState({ title, children, action }: { title: string; children?: ReactNode; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-center gap-2 px-6 py-12 text-center">
      <p className="text-sm font-medium text-ink">{title}</p>
      {children ? <div className="max-w-md text-[13px] text-ink-subtle">{children}</div> : null}
      {action ? <div className="mt-2">{action}</div> : null}
    </div>
  );
}
