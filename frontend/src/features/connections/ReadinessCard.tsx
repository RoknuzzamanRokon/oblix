"use client";

import { Check, X } from "lucide-react";

import { Card } from "@/components/Card";
import { StatusPill } from "@/components/StatusPill";
import { cn } from "@/components/ui/cn";
import { Loading } from "@/components/ui/Feedback";
import { useApi } from "@/lib/hooks/useApi";
import type { Readiness } from "@/types/connections";

function Check_({ ok, label, detail }: { ok: boolean; label: string; detail?: string }) {
  return (
    <li className="flex items-start gap-2.5">
      <span
        className={cn(
          "mt-0.5 flex size-4 shrink-0 items-center justify-center rounded-full",
          ok ? "bg-ok/15 text-ok-text" : "bg-err/15 text-err-text",
        )}
        aria-hidden
      >
        {ok ? <Check size={11} strokeWidth={2.5} /> : <X size={11} strokeWidth={2.5} />}
      </span>
      <span className="flex min-w-0 flex-col">
        <span className={cn("text-[13px]", ok ? "text-ink-muted" : "text-ink")}>{label}</span>
        {detail ? <span className="truncate font-mono text-[11px] text-ink-faint">{detail}</span> : null}
      </span>
      <span className="sr-only">{ok ? "passed" : "failed"}</span>
    </li>
  );
}

export function ReadinessCard({ profileId, supplierSlug, version }: { profileId: number; supplierSlug: string; version: number }) {
  const { data } = useApi<Readiness>(`/api/v1/admin/profiles/${profileId}/readiness?v=${version}`);
  const known = new Set<string>();
  return (
    <Card
      title="Readiness"
      action={data ? <StatusPill tone={data.ready ? "ok" : "warn"}>{data.ready ? "Ready" : "Not ready"}</StatusPill> : null}
    >
      {!data ? (
        <Loading rows={4} />
      ) : (
        <div className="flex flex-col gap-4">
          <ul className="flex flex-col gap-2.5">
            <Check_ ok={data.adapter_available} label="Adapter installed" detail={supplierSlug} />
            <Check_ ok={Boolean(data.base_url)} label="Base URL set" detail={data.base_url ?? undefined} />
            <Check_ ok={Boolean(data.auth_type)} label="Authentication type" detail={data.auth_type ?? undefined} />
            <Check_
              ok={data.missing_credentials.length === 0}
              label={
                data.missing_credentials.length === 0
                  ? `Required credentials (${data.required_credentials.length})`
                  : `Missing ${data.missing_credentials.length} of ${data.required_credentials.length} credentials`
              }
              detail={data.missing_credentials.join(", ") || undefined}
            />
            {data.problems
              .filter((p) => {
                if (known.has(p)) return false;
                known.add(p);
                return true;
              })
              .map((p) => (
                <Check_ key={p} ok={false} label={p} />
              ))}
          </ul>
          {data.supported_operations.length > 0 ? (
            <div className="flex flex-col gap-1.5 border-t border-line-soft pt-3">
              <span className="text-[11px] text-ink-subtle">Operations</span>
              <div className="flex flex-wrap gap-1">
                {data.supported_operations.map((op) => (
                  <span key={op} className="rounded border border-line-field bg-raised px-1.5 py-0.5 font-mono text-[11px] text-ink-soft">
                    {op}
                  </span>
                ))}
              </div>
            </div>
          ) : null}
        </div>
      )}
    </Card>
  );
}
