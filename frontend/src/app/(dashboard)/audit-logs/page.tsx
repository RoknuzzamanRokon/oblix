import { PageHeader } from "@/components/PageHeader";
import { AuditLogList } from "@/features/audit/AuditLogList";
import { NoAccess, RequirePermission } from "@/features/auth/RequirePermission";

export const metadata = { title: "Audit logs" };

export default function AuditLogsPage() {
  return (
    <>
      <PageHeader title="Audit logs" description="Security-relevant actions. Click a row to see its sanitized metadata." />
      <RequirePermission permission="audit.read" fallback={<NoAccess />}>
        <AuditLogList />
      </RequirePermission>
    </>
  );
}
