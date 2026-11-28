import { Plus } from "lucide-react";

import { PageHeader } from "@/components/PageHeader";
import { PageFrame } from "@/components/shell/PageFrame";
import { ButtonLink } from "@/components/ui/Button";
import { NoAccess, RequirePermission } from "@/features/auth/RequirePermission";
import { OverviewMeta } from "@/features/auth/OverviewMeta";
import { DashboardOverview } from "@/features/DashboardOverview";

export const metadata = { title: "Overview" };

export default function OverviewPage() {
  return (
    <PageFrame
      crumbs={[{ label: "Overview" }]}
      actions={
        <RequirePermission permission="profiles.write">
          <ButtonLink href="/connections?new=1" variant="primary" icon={Plus}>
            New connection
          </ButtonLink>
        </RequirePermission>
      }
    >
      <PageHeader title="Overview" meta={<OverviewMeta />} />
      <RequirePermission permission="dashboard.read" fallback={<NoAccess />}>
        <DashboardOverview />
      </RequirePermission>
    </PageFrame>
  );
}
