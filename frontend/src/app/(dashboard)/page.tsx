import { PageHeader } from "@/components/PageHeader";
import { RequirePermission } from "@/features/auth/RequirePermission";
import { DashboardOverview } from "@/features/DashboardOverview";
import { SystemStatus } from "@/features/SystemStatus";

export const metadata = { title: "Dashboard" };

export default function OverviewPage() {
  return (
    <>
      <PageHeader title="Dashboard" description="Clients, suppliers and connections managed by OBLIX." />
      <div className="space-y-6">
        <RequirePermission permission="dashboard.read">
          <DashboardOverview />
        </RequirePermission>
        <SystemStatus />
      </div>
    </>
  );
}
