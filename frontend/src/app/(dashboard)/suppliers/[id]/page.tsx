import { SupplierDetail } from "@/features/suppliers/SupplierDetail";

export const metadata = { title: "Supplier" };

export default async function SupplierPage(props: PageProps<"/suppliers/[id]">) {
  const { id } = await props.params;
  return <SupplierDetail id={id} />;
}
