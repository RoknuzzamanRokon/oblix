import { PageHeader } from "@/components/PageHeader";
import { PageFrame } from "@/components/shell/PageFrame";
import { AuditLogList } from "@/features/audit/AuditLogList";
import { NoAccess, RequirePermission } from "@/features/auth/RequirePermission";

export const metadata = { title: "Audit log" };

export default function AuditLogsPage() {
  return (
    <PageFrame crumbs={[{ label: "Audit log" }]} wide>
      <PageHeader title="Audit log" description="Append-only record of security-relevant actions. Rows are never edited or deleted." />
      <RequirePermission permission="audit.read" fallback={<NoAccess />}>
        <AuditLogList />
      </RequirePermission>
    </PageFrame>
  );
}
