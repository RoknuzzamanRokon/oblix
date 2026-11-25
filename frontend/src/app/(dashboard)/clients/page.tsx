import { PageHeader } from "@/components/PageHeader";
import { ClientList } from "@/features/clients/ClientList";

export const metadata = { title: "Clients" };

export default function ClientsPage() {
  return (
    <>
      <PageHeader title="Clients" description="Tenants that use OBLIX. Each client has its own supplier connections and API tokens." />
      <ClientList />
    </>
  );
}
