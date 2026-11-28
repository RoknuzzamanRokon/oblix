import { Suspense } from "react";

import { LiveTraffic } from "@/features/traffic/LiveTraffic";

export const metadata = { title: "Live traffic" };

export default function TrafficPage() {
  return (
    <Suspense>
      <LiveTraffic />
    </Suspense>
  );
}
