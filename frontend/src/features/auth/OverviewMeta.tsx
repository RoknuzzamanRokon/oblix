"use client";

import { Badge } from "@/components/StatusPill";
import { useAuth } from "@/features/auth/AuthProvider";

const today = new Intl.DateTimeFormat(undefined, { weekday: "long", day: "numeric", month: "long" });

export function OverviewMeta() {
  const { admin } = useAuth();
  return (
    <>
      <span>{today.format(new Date())} · signed in as</span>
      {admin.roles.map((r) => (
        <Badge key={r}>{r}</Badge>
      ))}
    </>
  );
}
