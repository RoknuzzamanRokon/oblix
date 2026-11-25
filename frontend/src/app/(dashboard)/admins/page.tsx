import { PageHeader } from "@/components/PageHeader";
import { AdminList } from "@/features/admins/AdminList";
import { NoAccess, RequirePermission } from "@/features/auth/RequirePermission";

export const metadata = { title: "Administrators" };

export default function AdminsPage() {
  return (
    <>
      <PageHeader title="Administrators & roles" description="Who can manage OBLIX and what each role allows." />
      <RequirePermission permission="admins.read" fallback={<NoAccess />}>
        <AdminList />
      </RequirePermission>
    </>
  );
}
