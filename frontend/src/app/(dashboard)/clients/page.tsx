import { PageHeader } from "@/components/PageHeader";
import { PageFrame } from "@/components/shell/PageFrame";
import { ClientList } from "@/features/clients/ClientList";

export const metadata = { title: "Clients" };

export default function ClientsPage() {
  return (
    <PageFrame crumbs={[{ label: "Clients" }]}>
      <PageHeader title="Clients" description="Each client has its own supplier connections, credentials and API tokens." />
      <ClientList />
    </PageFrame>
  );
}
