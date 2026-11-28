"use client";

import { Pencil, Plus } from "lucide-react";
import { useState } from "react";

import { Card } from "@/components/Card";
import { Badge } from "@/components/StatusPill";
import { Button } from "@/components/ui/Button";
import { ErrorBanner, Loading, SuccessBanner } from "@/components/ui/Feedback";
import { inputClass } from "@/components/ui/Field";
import { Table, Td, Th, Tr } from "@/components/ui/Table";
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
  const { can } = useAuth();
  const { data, error } = useApi<EndpointsView>(`/api/v1/admin/profiles/${profileId}/endpoints?v=${version}`);
  const [editing, setEditing] = useState(false);
  const overrides = data?.overrides.length ?? 0;

  return (
    <Card
      flush
      title="Endpoints"
      meta={data ? (overrides ? `${overrides} override${overrides === 1 ? "" : "s"}` : "Adapter defaults") : undefined}
      action={
        can("profiles.write") && data && !editing ? (
          <Button size="sm" icon={Pencil} onClick={() => setEditing(true)}>
            Edit overrides
          </Button>
        ) : null
      }
    >
      <div className="flex flex-col gap-3 px-5 empty:hidden">
        <ErrorBanner message={error ?? data?.error ?? null} />
      </div>
      {!data ? (
        error ? null : (
          <div className="p-5">
            <Loading />
          </div>
        )
      ) : (
        <>
          {data.endpoints.length > 0 ? (
            <Table
              head={
                <tr>
                  <Th>Operation</Th>
                  <Th>Method</Th>
                  <Th>Effective URL</Th>
                  <Th>Source</Th>
                </tr>
              }
            >
              {data.endpoints.map((e) => (
                <Tr key={e.endpoint_key}>
                  <Td className="font-mono text-xs text-ink">{e.endpoint_key}</Td>
                  <Td className="font-mono text-[11px] text-ink-subtle">{e.http_method}</Td>
                  <Td className="max-w-[22rem] truncate font-mono text-xs text-ink-soft">
                    <span title={e.url}>{e.url}</span>
                  </Td>
                  <Td>{e.source === "override" ? <Badge tone="accent">override</Badge> : <span className="text-xs text-ink-faint">adapter</span>}</Td>
                </Tr>
              ))}
            </Table>
          ) : (
            <p className="px-5 pb-5 text-sm text-ink-subtle">The adapter declares no endpoints.</p>
          )}
          {editing ? <OverridesEditor key={version} view={data} onDone={() => setEditing(false)} onChanged={onChanged} /> : null}
        </>
      )}
    </Card>
  );
}

function OverridesEditor({ view, onDone, onChanged }: { view: EndpointsView; onDone: () => void; onChanged: () => void }) {
  const [rows, setRows] = useState<Row[]>(toRows(view));
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const update = (i: number, patch: Partial<Row>) => setRows((prev) => prev.map((r, j) => (j === i ? { ...r, ...patch } : r)));
  const operations = view.endpoints.map((e) => e.endpoint_key);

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
      setSaved("Endpoint overrides saved.");
      onChanged();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex flex-col gap-3 border-t border-line bg-[#0c0d0e] px-5 py-4">
      <div className="flex flex-col gap-0.5">
        <span className="text-[13px] font-medium">Overrides</span>
        <span className="text-xs text-ink-subtle">Leave a field empty to keep the profile base URL or the adapter&apos;s path and method.</span>
      </div>
      <datalist id="endpoint_ops">
        {operations.map((o) => (
          <option key={o} value={o} />
        ))}
      </datalist>
      {rows.length === 0 ? <p className="text-sm text-ink-subtle">No overrides. Adapter defaults are used.</p> : null}
      {rows.map((r, i) => (
        <div key={i} className="grid gap-2 sm:grid-cols-[9rem_1fr_1fr_6.5rem_auto]">
          <input aria-label="Operation" list="endpoint_ops" className={`${inputClass} font-mono`} placeholder="availability" value={r.endpoint_key} onChange={(e) => update(i, { endpoint_key: e.target.value })} />
          <input aria-label="Base URL override" className={`${inputClass} font-mono`} placeholder="profile base URL" value={r.base_url} onChange={(e) => update(i, { base_url: e.target.value })} />
          <input aria-label="Path override" className={`${inputClass} font-mono`} placeholder="adapter path" value={r.path} onChange={(e) => update(i, { path: e.target.value })} />
          <select aria-label="Method" className={inputClass} value={r.http_method} onChange={(e) => update(i, { http_method: e.target.value })}>
            <option value="">default</option>
            {["GET", "POST", "PUT", "PATCH", "DELETE"].map((m) => (
              <option key={m}>{m}</option>
            ))}
          </select>
          <Button variant="ghost" onClick={() => setRows((prev) => prev.filter((_, j) => j !== i))}>
            Remove
          </Button>
        </div>
      ))}
      <ErrorBanner message={error} />
      <SuccessBanner message={saved} />
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Button size="sm" icon={Plus} onClick={() => setRows((prev) => [...prev, { endpoint_key: "", base_url: "", path: "", http_method: "", content_type: "", extra: null }])}>
          Add override
        </Button>
        <div className="flex gap-2">
          <Button variant="ghost" onClick={onDone}>
            Close
          </Button>
          <Button variant="primary" onClick={() => void save()} disabled={busy}>
            {busy ? "Saving…" : "Save overrides"}
          </Button>
        </div>
      </div>
    </div>
  );
}
