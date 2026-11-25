"use client";

import { useState } from "react";

import { Card } from "@/components/Card";
import { Status } from "@/components/StatusPill";
import { Button } from "@/components/ui/Button";
import { ErrorBanner } from "@/components/ui/Feedback";
import { useAuth } from "@/features/auth/AuthProvider";
import { apiFetch, errorMessage } from "@/lib/api";
import { formatDateTime } from "@/lib/format";
import { useApi } from "@/lib/hooks/useApi";
import type { Paginated } from "@/types/api";
import type { ConnectionTest } from "@/types/connections";

export function TestsCard({ profileId }: { profileId: number }) {
  const { can } = useAuth();
  const { data, reload } = useApi<Paginated<ConnectionTest>>(`/api/v1/admin/profiles/${profileId}/tests?page_size=10`);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function run() {
    setBusy(true);
    setError(null);
    try {
      await apiFetch<ConnectionTest>(`/api/v1/admin/profiles/${profileId}/test`, { method: "POST" });
      reload();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card title="Connection tests">
      {can("connections.test") ? (
        <Button className="mb-4 w-full" onClick={() => void run()} disabled={busy}>
          {busy ? "Testing…" : "Run connection test"}
        </Button>
      ) : null}
      <ErrorBanner message={error} />
      {data && data.items.length === 0 ? <p className="text-sm text-slate-500">No tests yet.</p> : null}
      <ul className="space-y-3">
        {data?.items.map((t) => (
          <li key={t.id} className="rounded-md border border-slate-200 p-3 text-sm">
            <div className="flex items-center justify-between">
              <Status value={t.status} />
              <span className="text-xs text-slate-500">{t.latency_ms ?? "—"} ms</span>
            </div>
            {t.safe_message ? <p className="mt-2 text-xs text-slate-600">{t.safe_message}</p> : null}
            <p className="mt-1 text-[11px] text-slate-400">
              {formatDateTime(t.tested_at)}
              {t.error_code ? ` · ${t.error_code}` : ""}
            </p>
          </li>
        ))}
      </ul>
    </Card>
  );
}
