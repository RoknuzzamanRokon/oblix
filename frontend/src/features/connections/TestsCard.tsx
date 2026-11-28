"use client";

import { Card } from "@/components/Card";
import { Dot } from "@/components/StatusPill";
import { Loading } from "@/components/ui/Feedback";
import { formatLatency, formatRelative } from "@/lib/format";
import { useApi } from "@/lib/hooks/useApi";
import type { Paginated } from "@/types/api";
import type { ConnectionTest } from "@/types/connections";

export function TestsCard({ profileId, version }: { profileId: number; version: number }) {
  const { data } = useApi<Paginated<ConnectionTest>>(`/api/v1/admin/profiles/${profileId}/tests?page_size=8&v=${version}`);
  return (
    <Card title="Connection tests" meta={data ? `${data.total} total` : undefined}>
      {!data ? (
        <Loading rows={3} />
      ) : data.items.length === 0 ? (
        <p className="text-sm text-ink-subtle">No tests yet. Run one once the credentials are set.</p>
      ) : (
        <ul className="flex flex-col">
          {data.items.map((t) => (
            <li key={t.id} className="flex flex-col gap-0.5 border-t border-line-soft py-2.5 first:border-t-0 first:pt-0 last:pb-0">
              <div className="flex items-center gap-2 text-[13px]">
                <Dot tone={t.status === "success" ? "ok" : "error"} />
                <span className={t.status === "success" ? "text-ink-muted" : "text-err-text"}>
                  {t.status === "success" ? "Passed" : (t.error_code ?? "Failed")}
                </span>
                <span className="ml-auto font-mono text-xs text-ink-subtle">{formatLatency(t.latency_ms)}</span>
              </div>
              {t.safe_message && t.status !== "success" ? <p className="pl-4 text-xs text-ink-soft">{t.safe_message}</p> : null}
              <span className="pl-4 text-[11px] text-ink-faint">{formatRelative(t.tested_at)}</span>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}
