"use client";

import { Check } from "lucide-react";
import { Fragment } from "react";

import { Card } from "@/components/Card";
import { PageHeader } from "@/components/PageHeader";
import { Badge, Status } from "@/components/StatusPill";
import { PageFrame } from "@/components/shell/PageFrame";
import { ErrorBanner, Loading } from "@/components/ui/Feedback";
import { Table, Td, Th, Tr, TwoLine } from "@/components/ui/Table";
import { useAuth } from "@/features/auth/AuthProvider";
import { NoAccess } from "@/features/auth/RequirePermission";
import { formatDateTime, formatRelative } from "@/lib/format";
import { useApi } from "@/lib/hooks/useApi";
import type { AdminSummary, RoleInfo } from "@/types/governance";

const GROUP_LABELS: Record<string, string> = {
  dashboard: "Dashboard",
  clients: "Clients",
  suppliers: "Suppliers",
  profiles: "Connections",
  credentials: "Credentials",
  connections: "Connection tests",
  tokens: "Client tokens",
  audit: "Audit log",
  admins: "Administrators",
};

function groupPermissions(roles: RoleInfo[]): [string, string[]][] {
  const all = [...new Set(roles.flatMap((r) => r.permissions))].sort();
  const groups = new Map<string, string[]>();
  for (const p of all) {
    const key = p.split(".")[0];
    groups.set(key, [...(groups.get(key) ?? []), p]);
  }
  const order = Object.keys(GROUP_LABELS);
  return [...groups.entries()].sort(([a], [b]) => (order.indexOf(a) + 1 || 99) - (order.indexOf(b) + 1 || 99));
}

export function AdminsScreen() {
  const { can, admin: me } = useAuth();
  const allowed = can("admins.read");
  const admins = useApi<AdminSummary[]>(allowed ? "/api/v1/admin/admins" : null);
  const roles = useApi<RoleInfo[]>(allowed ? "/api/v1/admin/roles" : null);
  const groups = groupPermissions(roles.data ?? []);

  return (
    <PageFrame crumbs={[{ label: "Administrators" }]} wide>
      <PageHeader title="Administrators" description="People who can sign in to the OBLIX dashboard, and what each role allows." />
      {!allowed ? (
        <NoAccess />
      ) : (
        <>
          <ErrorBanner message={admins.error ?? roles.error} />
          <Card flush title="People" meta={admins.data ? `${admins.data.length}` : undefined}>
            {admins.loading && !admins.data ? <Loading rows={3} /> : null}
            {admins.data ? (
              <Table
                head={
                  <tr>
                    <Th>Administrator</Th>
                    <Th>Roles</Th>
                    <Th>Status</Th>
                    <Th>Last sign-in</Th>
                    <Th className="text-right">Added</Th>
                  </tr>
                }
              >
                {admins.data.map((a) => (
                  <Tr key={a.id}>
                    <Td>
                      <TwoLine
                        primary={
                          <span>
                            {a.full_name}
                            {me.email === a.email ? <span className="ml-2 text-xs text-ink-faint">you</span> : null}
                          </span>
                        }
                        secondary={a.email}
                      />
                    </Td>
                    <Td>
                      <span className="inline-flex flex-wrap gap-1">
                        {a.roles.map((r) => (
                          <Badge key={r} tone={r === "super_admin" ? "accent" : "neutral"}>
                            {r}
                          </Badge>
                        ))}
                      </span>
                    </Td>
                    <Td>
                      <Status value={a.status} />
                    </Td>
                    <Td className="text-ink-subtle" title={a.last_login_at ? formatDateTime(a.last_login_at) : undefined}>
                      {a.last_login_at ? formatRelative(a.last_login_at) : <span className="text-ink-faint">Never</span>}
                    </Td>
                    <Td className="text-right text-ink-subtle">{formatRelative(a.created_at)}</Td>
                  </Tr>
                ))}
              </Table>
            ) : null}
            <p className="border-t border-line-soft px-5 py-3 text-xs text-ink-faint">
              Add administrators on the server with <code className="font-mono text-ink-subtle">python -m app.cli create-admin</code>.
            </p>
          </Card>

          <Card flush title="Role permissions" meta="Roles are fixed in code; assign them per administrator.">
            {roles.loading && !roles.data ? <Loading rows={6} /> : null}
            {roles.data ? (
              <Table
                head={
                  <tr>
                    <Th>Permission</Th>
                    {roles.data.map((r) => (
                      <Th key={r.name} className="text-center" title={r.description ?? undefined}>
                        <span className="font-mono">{r.name}</span>
                      </Th>
                    ))}
                  </tr>
                }
              >
                {groups.map(([group, perms]) => (
                  <Fragment key={group}>
                    <tr className="border-t border-line">
                      <td colSpan={roles.data!.length + 1} className="bg-[#0c0d0e] px-5 py-1.5 text-[11px] font-medium text-ink-subtle">
                        {GROUP_LABELS[group] ?? group}
                      </td>
                    </tr>
                    {perms.map((p) => (
                      <Tr key={p}>
                        <Td className="font-mono text-xs text-ink-muted">{p}</Td>
                        {roles.data!.map((r) => (
                          <Td key={r.name} className="text-center">
                            {r.permissions.includes(p) ? (
                              <Check size={14} strokeWidth={2.4} className="mx-auto text-accent-text" aria-label="Allowed" />
                            ) : (
                              <span className="text-ink-faint" aria-label="Not allowed">
                                ·
                              </span>
                            )}
                          </Td>
                        ))}
                      </Tr>
                    ))}
                  </Fragment>
                ))}
              </Table>
            ) : null}
          </Card>
        </>
      )}
    </PageFrame>
  );
}
