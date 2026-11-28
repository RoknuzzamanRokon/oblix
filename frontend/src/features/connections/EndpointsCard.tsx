"use client";

import { useState } from "react";

import { Card } from "@/components/Card";
import { Button } from "@/components/ui/Button";
import { ErrorBanner, Loading, SuccessBanner } from "@/components/ui/Feedback";
import { inputClass } from "@/components/ui/Field";
import { Table, Td, Th } from "@/components/ui/Table";
import { useAuth } from "@/features/auth/AuthProvider";
import { apiFetch, errorMessage } from "@/lib/api";
import { useApi } from "@/lib/hooks/useApi";
import type { EndpointOverride, EndpointsView } from "@/types/connections";

type Row = { endpoint_key: string; base_url: string; path: string; http_method: string; content_type: string; extra: EndpointOverride["extra_config"] };

function toRows(view: EndpointsView): Row[] {
  return view.overrides.map((o) => ({
    endpoint_key: o.endpoint_key,
    base_url: o.base_url ?? "",
    path: o.path ?? "",
    http_method: o.http_method ?? "",
    content_type: o.content_type ?? "",
    extra: o.extra_config,
  }));
}

export function EndpointsCard({ profileId, version, onChanged }: { profileId: number; version: number; onChanged: () => void }) {
  const { data, error } = useApi<EndpointsView>(`/api/v1/admin/profiles/${profileId}/endpoints?v=${version}`);
  return (
    <Card title="API endpoints">
      <ErrorBanner message={error} />
      {!data ? (error ? null : <Loading />) : <EndpointsEditor key={version} view={data} onChanged={onChanged} />}
    </Card>
  );
}

function EndpointsEditor({ view, onChanged }: { view: EndpointsView; onChanged: () => void }) {
  const { can } = useAuth();
  const editable = can("profiles.write");
  const [rows, setRows] = useState<Row[]>(toRows(view));
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const update = (i: number, patch: Partial<Row>) => setRows((prev) => prev.map((r, j) => (j === i ? { ...r, ...patch } : r)));

  async function save() {
    setBusy(true);
    setError(null);
    setSaved(null);
    try {
      await apiFetch(`/api/v1/admin/profiles/${view.profile_id}/endpoints`, {
        method: "PUT",
        json: rows
          .filter((r) => r.endpoint_key.trim())
          .map((r) => ({
            endpoint_key: r.endpoint_key.trim(),
            base_url: r.base_url.trim() || null,
            path: r.path.trim() || null,
            http_method: r.http_method || null,
            content_type: r.content_type.trim() || null,
            extra_config: r.extra,
          })),
      });
      setSaved("Endpoints saved.");
      onChanged();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-4">
      {view.error ? <ErrorBanner message={view.error} /> : null}
      {view.endpoints.length > 0 ? (
        <Table
          head={
            <tr>
              <Th>Operation</Th>
              <Th>Effective URL</Th>
              <Th>Method</Th>
              <Th>Source</Th>
            </tr>
          }
        >
          {view.endpoints.map((e) => (
            <tr key={e.endpoint_key}>
              <Td className="font-mono text-xs">{e.endpoint_key}</Td>
              <Td className="max-w-md truncate font-mono text-xs text-ink-soft" >
                <span title={e.url}>{e.url}</span>
              </Td>
              <Td className="font-mono text-xs">{e.http_method}</Td>
              <Td className="text-xs text-ink-subtle">{e.source}</Td>
            </tr>
          ))}
        </Table>
      ) : null}

      <div>
        <p className="mb-2 text-xs font-medium text-ink-soft">Overrides</p>
        <p className="mb-3 text-xs text-ink-subtle">
          Leave a field empty to use the profile base URL or the adapter&apos;s default path / method.
        </p>
        <div className="space-y-2">
          {rows.length === 0 ? <p className="text-sm text-ink-subtle">No overrides — adapter defaults are used.</p> : null}
          {rows.map((r, i) => (
            <div key={i} className="grid gap-2 sm:grid-cols-[8rem_1fr_1fr_6rem_auto]">
              <input aria-label="Operation" className={`${inputClass} font-mono`} placeholder="availability" value={r.endpoint_key} disabled={!editable} onChange={(e) => update(i, { endpoint_key: e.target.value })} />
              <input aria-label="Base URL override" className={`${inputClass} font-mono`} placeholder="(profile base URL)" value={r.base_url} disabled={!editable} onChange={(e) => update(i, { base_url: e.target.value })} />
              <input aria-label="Path override" className={`${inputClass} font-mono`} placeholder="(adapter path)" value={r.path} disabled={!editable} onChange={(e) => update(i, { path: e.target.value })} />
              <select aria-label="Method" className={inputClass} value={r.http_method} disabled={!editable} onChange={(e) => update(i, { http_method: e.target.value })}>
                <option value="">default</option>
                {["GET", "POST", "PUT", "PATCH", "DELETE"].map((m) => (
                  <option key={m}>{m}</option>
                ))}
              </select>
              {editable ? (
                <Button variant="ghost" onClick={() => setRows((prev) => prev.filter((_, j) => j !== i))}>
                  Remove
                </Button>
              ) : null}
            </div>
          ))}
        </div>
      </div>
      <ErrorBanner message={error} />
      <SuccessBanner message={saved} />
      {editable ? (
        <div className="flex justify-between">
          <Button variant="secondary" onClick={() => setRows((prev) => [...prev, { endpoint_key: "", base_url: "", path: "", http_method: "", content_type: "", extra: null }])}>
            Add override
          </Button>
          <Button onClick={() => void save()} disabled={busy}>
            {busy ? "Saving…" : "Save endpoints"}
          </Button>
        </div>
      ) : null}
    </div>
  );
}
