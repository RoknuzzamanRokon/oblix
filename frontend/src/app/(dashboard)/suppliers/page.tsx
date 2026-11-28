import { Suspense } from "react";

import { SuppliersScreen } from "@/features/suppliers/SuppliersScreen";

export const metadata = { title: "Suppliers" };

export default function SuppliersPage() {
  return (
    <Suspense>
      <SuppliersScreen />
    </Suspense>
  );
}
