"use client";

import { Fragment, useState } from "react";

import { EmptyState, ErrorBanner, Loading } from "@/components/ui/Feedback";
import { Select, TextInput } from "@/components/ui/Field";
import { Pagination } from "@/components/ui/Pagination";
import { Table, Td, Th } from "@/components/ui/Table";
import { formatDateTime } from "@/lib/format";
import { buildQuery, useApi, useDebounced } from "@/lib/hooks/useApi";
import type { Paginated } from "@/types/api";
import type { AuditLog } from "@/types/governance";

const RESOURCE_TYPES = ["admin_user", "client", "supplier", "profile", "client_api_token"];

export function AuditLogList() {
  const [action, setAction] = useState("");
  const [resourceType, setResourceType] = useState("");
  const [page, setPage] = useState(1);
  const [open, setOpen] = useState<number | null>(null);
  const term = useDebounced(action);
  const { data, error, loading } = useApi<Paginated<AuditLog>>(
    `/api/v1/admin/audit-logs${buildQuery({ action: term, resource_type: resourceType, page, page_size: 50 })}`,
  );

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-3">
        <TextInput
          aria-label="Action prefix"
          className="max-w-xs font-mono"
          placeholder="action prefix, e.g. credential."
          value={action}
          onChange={(e) => {
            setAction(e.target.value);
            setPage(1);
          }}
        />
        <Select aria-label="Resource type" className="w-48" value={resourceType} onChange={(e) => { setResourceType(e.target.value); setPage(1); }}>
          <option value="">Any resource</option>
          {RESOURCE_TYPES.map((r) => (
            <option key={r} value={r}>
              {r}
            </option>
          ))}
        </Select>
      </div>
      <ErrorBanner message={error} />
      {loading && !data ? <Loading /> : null}
      {data && data.items.length === 0 ? <EmptyState title="No audit events match" /> : null}
      {data && data.items.length > 0 ? (
        <>
          <Table
            head={
              <tr>
                <Th>Time</Th>
                <Th>Actor</Th>
                <Th>Action</Th>
                <Th>Resource</Th>
                <Th>IP</Th>
              </tr>
            }
          >
            {data.items.map((a) => (
              <Fragment key={a.id}>
                <tr className="cursor-pointer hover:bg-slate-50" onClick={() => setOpen(open === a.id ? null : a.id)}>
                  <Td className="whitespace-nowrap text-xs text-slate-500">{formatDateTime(a.created_at)}</Td>
                  <Td className="text-xs">
                    {a.actor_label ?? a.actor_type}
                    <span className="ml-1 text-slate-400">({a.actor_type})</span>
                  </Td>
                  <Td className="font-mono text-xs">{a.action}</Td>
                  <Td className="font-mono text-xs text-slate-500">
                    {a.resource_type ? `${a.resource_type}#${a.resource_id}` : "—"}
                  </Td>
                  <Td className="font-mono text-xs text-slate-500">{a.ip_address ?? "—"}</Td>
                </tr>
                {open === a.id ? (
                  <tr className="bg-slate-50">
                    <td colSpan={5} className="px-4 py-3">
                      <pre className="overflow-x-auto rounded bg-white p-3 font-mono text-xs text-slate-700 ring-1 ring-slate-200">
                        {JSON.stringify({ metadata: a.safe_metadata, client_id: a.client_id, request_id: a.request_id }, null, 2)}
                      </pre>
                    </td>
                  </tr>
                ) : null}
              </Fragment>
            ))}
          </Table>
          <Pagination page={data.page} pageSize={data.page_size} total={data.total} onPage={setPage} />
        </>
      ) : null}
    </div>
  );
}
