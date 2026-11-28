"use client";

import { useEffect, useState } from "react";

import { Card } from "@/components/Card";
import { StatusPill } from "@/components/StatusPill";
import { ApiError, apiFetch } from "@/lib/api";
import type { HealthResponse, ReadinessResponse } from "@/types/api";

type State =
  | { kind: "loading" }
  | { kind: "ok"; health: HealthResponse; ready: ReadinessResponse | null }
  | { kind: "error"; message: string };

export function SystemStatus() {
  const [state, setState] = useState<State>({ kind: "loading" });

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const health = await apiFetch<HealthResponse>("/api/v1/health");
        const ready = await apiFetch<ReadinessResponse>("/api/v1/health/ready").catch(() => null);
        if (!cancelled) setState({ kind: "ok", health, ready });
      } catch (err) {
        const message = err instanceof ApiError ? err.message : "Unexpected error.";
        if (!cancelled) setState({ kind: "error", message });
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <Card title="System status">
      {state.kind === "loading" && <p className="text-sm text-ink-subtle">Checking backend…</p>}
      {state.kind === "error" && (
        <div className="flex items-center gap-3">
          <StatusPill tone="error">API offline</StatusPill>
          <p className="text-sm text-ink-subtle">{state.message}</p>
        </div>
      )}
      {state.kind === "ok" && (
        <dl className="grid grid-cols-2 gap-4 text-sm sm:grid-cols-4">
          <div>
            <dt className="text-ink-subtle">API</dt>
            <dd className="mt-1"><StatusPill tone="ok">{state.health.status}</StatusPill></dd>
          </div>
          <div>
            <dt className="text-ink-subtle">Database</dt>
            <dd className="mt-1">
              <StatusPill tone={state.ready?.database === "ok" ? "ok" : "error"}>
                {state.ready?.database ?? "unknown"}
              </StatusPill>
            </dd>
          </div>
          <div>
            <dt className="text-ink-subtle">Environment</dt>
            <dd className="mt-1 font-medium">{state.health.environment}</dd>
          </div>
          <div>
            <dt className="text-ink-subtle">Version</dt>
            <dd className="mt-1 font-mono">{state.health.version}</dd>
          </div>
        </dl>
      )}
    </Card>
  );
}
