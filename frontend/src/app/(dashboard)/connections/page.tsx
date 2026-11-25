import { PageHeader } from "@/components/PageHeader";
import { ConnectionList } from "@/features/connections/ConnectionList";

export const metadata = { title: "Connections" };

export default function ConnectionsPage() {
  return (
    <>
      <PageHeader
        title="Connections"
        description="Client-supplier connection profiles. Each owns its own credentials, endpoints and auth settings."
      />
      <ConnectionList />
    </>
  );
}
