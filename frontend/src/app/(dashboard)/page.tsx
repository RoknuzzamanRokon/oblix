import { PageHeader } from "@/components/PageHeader";
import { SystemStatus } from "@/features/SystemStatus";

export const metadata = { title: "Dashboard" };

export default function OverviewPage() {
  return (
    <>
      <PageHeader
        title="Dashboard"
        description="Clients, suppliers and connections managed by OBLIX."
      />
      <div className="space-y-6">
        <SystemStatus />
      </div>
    </>
  );
}
