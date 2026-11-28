import { PageHeader } from "@/components/PageHeader";
import { PageFrame } from "@/components/shell/PageFrame";
import { SupplierList } from "@/features/suppliers/SupplierList";

export const metadata = { title: "Suppliers" };

export default function SuppliersPage() {
  return (
    <PageFrame crumbs={[{ label: "Suppliers" }]} wide>
      <PageHeader title="Suppliers" description="Supplier integrations. Client-specific credentials live on connections, never here." />
      <SupplierList />
    </PageFrame>
  );
}
