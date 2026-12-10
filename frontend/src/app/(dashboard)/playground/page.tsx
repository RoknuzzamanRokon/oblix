import { Suspense } from "react";

import { PlaygroundScreen } from "@/features/playground/PlaygroundScreen";

export const metadata = { title: "Playground" };

export default function PlaygroundPage() {
  return (
    <Suspense>
      <PlaygroundScreen />
    </Suspense>
  );
}
