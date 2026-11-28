import { Suspense } from "react";

import { ConnectionsScreen } from "@/features/connections/ConnectionsScreen";

export const metadata = { title: "Connections" };

export default function ConnectionsPage() {
  return (
    <Suspense fallback={null}>
      <ConnectionsScreen />
    </Suspense>
  );
}
