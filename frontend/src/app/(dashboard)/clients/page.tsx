import { Suspense } from "react";

import { ClientsScreen } from "@/features/clients/ClientsScreen";

export const metadata = { title: "Clients" };

export default function ClientsPage() {
  return (
    <Suspense>
      <ClientsScreen />
    </Suspense>
  );
}
