import { PageHeader } from "@/components/PageHeader";
import { SupplierList } from "@/features/suppliers/SupplierList";

export const metadata = { title: "Suppliers" };

export default function SuppliersPage() {
  return (
    <>
      <PageHeader title="Suppliers" description="Supplier integrations. Client-specific credentials live on connections, never here." />
      <SupplierList />
    </>
  );
}
