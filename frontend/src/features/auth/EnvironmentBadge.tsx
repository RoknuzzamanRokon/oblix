"use client";

import { useEffect, useState } from "react";

const LABELS: Record<string, string> = { development: "Development", staging: "Staging", production: "Production" };

/** Which OBLIX instance this sign-in goes to, read from the public health endpoint. Hidden until known. */
export function EnvironmentBadge() {
  const [env, setEnv] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    fetch("/api/v1/health", { cache: "no-store" })
      .then((res) => (res.ok ? res.json() : null))
      .then((body: { environment?: string } | null) => {
        if (!cancelled && body?.environment) setEnv(body.environment);
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, []);

  if (!env) return null;
  const prod = env === "production";
  return (
    <span
      className={`rounded-full border px-2.5 py-0.5 font-mono text-[11px] ${prod ? "border-prod/40 bg-prod/10 text-prod-text" : "border-line bg-surface text-ink-subtle"}`}
      title="The OBLIX environment you are signing in to"
    >
      {LABELS[env] ?? env}
    </span>
  );
}
