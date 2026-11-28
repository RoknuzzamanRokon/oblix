"use client";

import Link from "next/link";

import { Card } from "@/components/Card";
import { Loading } from "@/components/ui/Feedback";
import { formatRelative } from "@/lib/format";
import { buildQuery, useApi } from "@/lib/hooks/useApi";
import type { Paginated } from "@/types/api";
import type { AuditLog } from "@/types/governance";

/** Recent audit events, optionally narrowed to a client or a resource. */
export function ActivityFeed({
  title = "Recent activity",
  clientId,
  resourceType,
  resourceId,
  limit = 5,
}: {
  title?: string;
  clientId?: number;
  resourceType?: string;
  resourceId?: number;
  limit?: number;
}) {
  const { data } = useApi<Paginated<AuditLog>>(
    `/api/v1/admin/audit-logs${buildQuery({ client_id: clientId, resource_type: resourceType, resource_id: resourceId, page_size: limit })}`,
  );
  return (
    <Card title={title}>
      {!data ? (
        <Loading rows={3} />
      ) : data.items.length === 0 ? (
        <p className="text-[13px] text-ink-subtle">Nothing recorded yet.</p>
      ) : (
        <ol className="flex flex-col gap-3 text-[13px]">
          {data.items.map((a) => (
            <li key={a.id} className="flex flex-col gap-0.5">
              <span className="text-ink-soft">
                <span className="text-ink-muted">{a.actor_label ?? a.actor_type}</span> · <span className="font-mono text-[12px]">{a.action}</span>
                {a.resource_type ? <span className="text-ink-subtle"> on {a.resource_type} #{a.resource_id}</span> : null}
              </span>
              <span className="text-xs text-ink-subtle">{formatRelative(a.created_at)}</span>
            </li>
          ))}
        </ol>
      )}
      <Link href="/audit-logs" className="mt-4 inline-block text-[13px] text-accent-text hover:underline">
        Open audit log
      </Link>
    </Card>
  );
}
