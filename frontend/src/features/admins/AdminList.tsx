"use client";

import { Card } from "@/components/Card";
import { Status } from "@/components/StatusPill";
import { ErrorBanner, Loading } from "@/components/ui/Feedback";
import { Table, Td, Th } from "@/components/ui/Table";
import { formatDateTime } from "@/lib/format";
import { useApi } from "@/lib/hooks/useApi";
import type { AdminSummary, RoleInfo } from "@/types/governance";

export function AdminList() {
  const admins = useApi<AdminSummary[]>("/api/v1/admin/admins");
  const roles = useApi<RoleInfo[]>("/api/v1/admin/roles");

  return (
    <div className="space-y-6">
      <ErrorBanner message={admins.error ?? roles.error} />
      {admins.loading && !admins.data ? <Loading /> : null}
      {admins.data ? (
        <Table
          head={
            <tr>
              <Th>Name</Th>
              <Th>Email</Th>
              <Th>Roles</Th>
              <Th>Status</Th>
              <Th>Last login</Th>
            </tr>
          }
        >
          {admins.data.map((a) => (
            <tr key={a.id}>
              <Td>{a.full_name}</Td>
              <Td className="text-slate-600">{a.email}</Td>
              <Td className="font-mono text-xs">{a.roles.join(", ")}</Td>
              <Td>
                <Status value={a.status} />
              </Td>
              <Td className="text-xs text-slate-500">{formatDateTime(a.last_login_at)}</Td>
            </tr>
          ))}
        </Table>
      ) : null}
      <p className="text-xs text-slate-500">
        Administrators are created with <code className="font-mono">python -m app.cli create-admin</code>.
      </p>
      <div className="grid gap-4 md:grid-cols-2">
        {roles.data?.map((r) => (
          <Card key={r.name} title={r.name}>
            <p className="mb-2 text-xs text-slate-500">{r.description}</p>
            <div className="flex flex-wrap gap-1">
              {r.permissions.map((p) => (
                <span key={p} className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] text-slate-600">
                  {p}
                </span>
              ))}
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
}
