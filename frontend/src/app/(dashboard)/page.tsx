import { PageHeader } from "@/components/PageHeader";
import { PageFrame } from "@/components/shell/PageFrame";
import { RequirePermission } from "@/features/auth/RequirePermission";
import { DashboardOverview } from "@/features/DashboardOverview";
import { SystemStatus } from "@/features/SystemStatus";

export const metadata = { title: "Overview" };

export default function OverviewPage() {
  return (
    <PageFrame crumbs={[{ label: "Overview" }]}>
      <PageHeader title="Overview" description="Clients, suppliers and connections managed by OBLIX." />
      <RequirePermission permission="dashboard.read">
        <DashboardOverview />
      </RequirePermission>
      <SystemStatus />
    </PageFrame>
  );
}
