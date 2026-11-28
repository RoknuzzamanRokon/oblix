import { PageHeader } from "@/components/PageHeader";
import { PageFrame } from "@/components/shell/PageFrame";
import { ConnectionList } from "@/features/connections/ConnectionList";

export const metadata = { title: "Connections" };

export default function ConnectionsPage() {
  return (
    <PageFrame crumbs={[{ label: "Connections" }]} wide>
      <PageHeader title="Connections" description="A connection links one client to one supplier in one environment, with its own credentials." />
      <ConnectionList />
    </PageFrame>
  );
}
