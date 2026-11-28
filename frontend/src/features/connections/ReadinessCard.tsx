"use client";

import { Card } from "@/components/Card";
import { StatusPill } from "@/components/StatusPill";
import { Loading } from "@/components/ui/Feedback";
import { useApi } from "@/lib/hooks/useApi";
import type { Readiness } from "@/types/connections";

export function ReadinessCard({ profileId, version }: { profileId: number; version: number }) {
  const { data } = useApi<Readiness>(`/api/v1/admin/profiles/${profileId}/readiness?v=${version}`);
  return (
    <Card title="Readiness">
      {!data ? (
        <Loading />
      ) : (
        <div className="space-y-3 text-sm">
          <StatusPill tone={data.ready ? "ok" : "warn"}>{data.ready ? "Ready to use" : "Needs attention"}</StatusPill>
          {data.problems.length > 0 ? (
            <ul className="list-disc space-y-1 pl-5 text-ink-soft">
              {data.problems.map((p) => (
                <li key={p}>{p}</li>
              ))}
            </ul>
          ) : null}
          <dl className="space-y-1 text-xs text-ink-subtle">
            <div className="flex justify-between">
              <dt>Auth type</dt>
              <dd className="font-mono">{data.auth_type ?? "—"}</dd>
            </div>
            <div className="flex justify-between">
              <dt>Operations</dt>
              <dd className="font-mono">{data.supported_operations.join(", ") || "—"}</dd>
            </div>
          </dl>
        </div>
      )}
    </Card>
  );
}
