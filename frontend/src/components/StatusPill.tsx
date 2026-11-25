type Tone = "ok" | "warn" | "error" | "neutral";

const TONES: Record<Tone, string> = {
  ok: "bg-emerald-50 text-emerald-700 ring-emerald-600/20",
  warn: "bg-amber-50 text-amber-700 ring-amber-600/20",
  error: "bg-rose-50 text-rose-700 ring-rose-600/20",
  neutral: "bg-slate-100 text-slate-600 ring-slate-500/20",
};

const STATUS_TONES: Record<string, Tone> = {
  active: "ok",
  success: "ok",
  ok: "ok",
  testing: "warn",
  suspended: "warn",
  disabled: "error",
  revoked: "error",
  expired: "error",
  failed: "error",
};

export function statusTone(status: string): Tone {
  return STATUS_TONES[status] ?? "neutral";
}

export function StatusPill({ tone, children }: { tone: Tone; children: React.ReactNode }) {
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset ${TONES[tone]}`}>
      <span className="size-1.5 rounded-full bg-current" aria-hidden />
      {children}
    </span>
  );
}

export function Status({ value }: { value: string }) {
  return <StatusPill tone={statusTone(value)}>{value}</StatusPill>;
}
