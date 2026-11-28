import { PageHeader } from "@/components/PageHeader";
import { PageFrame } from "@/components/shell/PageFrame";
import { AdminList } from "@/features/admins/AdminList";
import { NoAccess, RequirePermission } from "@/features/auth/RequirePermission";

export const metadata = { title: "Administrators" };

export default function AdminsPage() {
  return (
    <PageFrame crumbs={[{ label: "Administrators" }]}>
      <PageHeader title="Administrators" description="People who can sign in to the OBLIX dashboard, and what each role allows." />
      <RequirePermission permission="admins.read" fallback={<NoAccess />}>
        <AdminList />
      </RequirePermission>
    </PageFrame>
  );
}
