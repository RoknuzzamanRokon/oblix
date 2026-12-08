"use client";

import { Pencil, Plus, Power } from "lucide-react";
import Link from "next/link";
import { useState, type FormEvent } from "react";

import { Card } from "@/components/Card";
import { PageHeader } from "@/components/PageHeader";
import { Badge, Chips, Status } from "@/components/StatusPill";
import { Columns, PageFrame } from "@/components/shell/PageFrame";
import { Button } from "@/components/ui/Button";
import { ErrorBanner, Loading, SuccessBanner } from "@/components/ui/Feedback";
import { Field, TextArea, TextInput, inputClass } from "@/components/ui/Field";
import { Switch } from "@/components/ui/Switch";
import { Table, Td, Th, Tr } from "@/components/ui/Table";
import { ActivityFeed } from "@/features/ActivityFeed";
import { useAuth } from "@/features/auth/AuthProvider";
import { RequirePermission } from "@/features/auth/RequirePermission";
import { DeleteSupplierCard } from "@/features/suppliers/DeleteSupplierCard";
import { AdapterState } from "@/features/suppliers/SuppliersScreen";
import { apiFetch, errorMessage } from "@/lib/api";
import { formatDate, formatRelative } from "@/lib/format";
import { buildQuery, useApi } from "@/lib/hooks/useApi";
import type { Paginated } from "@/types/api";
import type { ProfileListItem } from "@/types/connections";
import { SUPPLIER_OPERATIONS, type AdapterInfo, type AllowedHost, type SupplierDetail as Detail } from "@/types/registry";

export function SupplierDetail({ id }: { id: string }) {
  const { can } = useAuth();
  const { data: supplier, error, loading, setData } = useApi<Detail>(`/api/v1/admin/suppliers/${encodeURIComponent(id)}`);
  const adapters = useApi<AdapterInfo[]>("/api/v1/admin/adapters");
  const [actionError, setActionError] = useState<string | null>(null);

  if (loading && !supplier) {
    return (
      <PageFrame crumbs={[{ label: "Suppliers", href: "/suppliers" }, { label: "…" }]}>
        <Loading rows={8} />
      </PageFrame>
    );
  }
  if (error || !supplier) {
    return (
      <PageFrame crumbs={[{ label: "Suppliers", href: "/suppliers" }, { label: "Not found" }]}>
        <ErrorBanner message={error ?? "Supplier not found."} />
      </PageFrame>
    );
  }

  const adapter = adapters.data?.find((a) => a.slug === supplier.slug) ?? null;

  async function toggle() {
    if (!supplier) return;
    const next = supplier.status === "disabled" ? "active" : "disabled";
    if (next === "disabled" && !window.confirm(`Disable ${supplier.supplier_name}? Every client connection that uses it stops working.`)) return;
    setActionError(null);
    try {
      setData(await apiFetch<Detail>(`/api/v1/admin/suppliers/${supplier.id}`, { method: "PATCH", json: { status: next } }));
    } catch (err) {
      setActionError(errorMessage(err));
    }
  }

  return (
    <PageFrame
      crumbs={[
        { label: "Suppliers", href: "/suppliers" },
        { label: supplier.supplier_code, mono: true },
      ]}
      actions={
        can("suppliers.write") ? (
          <Button icon={Power} onClick={() => void toggle()}>
            {supplier.status === "disabled" ? "Enable" : "Disable"}
          </Button>
        ) : null
      }
    >
      <PageHeader
        title={supplier.supplier_name}
        meta={
          <>
            <Status value={supplier.status} />
            <span className="font-mono">{supplier.slug}</span>
            {adapters.data ? <AdapterState installed={adapter !== null} name={adapter ? `${adapter.display_name} adapter` : null} /> : null}
            <span>Updated {formatRelative(supplier.updated_at)}</span>
          </>
        }
      />
      <ErrorBanner message={actionError} />
      <Columns
        main={
          <>
            <CapabilitiesCard key={`cap-${supplier.updated_at}`} supplier={supplier} adapter={adapter} onSaved={setData} />
            <HostsCard key={`hosts-${supplier.updated_at}`} supplier={supplier} onSaved={setData} />
            <ContractCard adapter={adapter} loading={!adapters.data} slug={supplier.slug} />
            <DetailsCard supplier={supplier} onSaved={setData} />
            {can("suppliers.delete") ? <DeleteSupplierCard supplier={supplier} /> : null}
          </>
        }
        side={
          <>
            {can("profiles.read") ? <UsageCard supplierId={supplier.id} /> : null}
            <RequirePermission permission="audit.read">
              <ActivityFeed title="Activity" resourceType="supplier" resourceId={supplier.id} limit={8} />
            </RequirePermission>
          </>
        }
      />
    </PageFrame>
  );
}

function CapabilitiesCard({ supplier, adapter, onSaved }: { supplier: Detail; adapter: AdapterInfo | null; onSaved: (s: Detail) => void }) {
  const { can } = useAuth();
  const editable = can("suppliers.write");
  const [enabled, setEnabled] = useState<Record<string, boolean>>(
    Object.fromEntries(supplier.capabilities.map((c) => [c.capability_code, c.is_supported])),
  );
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const adapterOps = new Set(adapter?.operations.map((o) => o.operation) ?? []);
  const notes = Object.fromEntries(supplier.capabilities.map((c) => [c.capability_code, c.notes]));
  const dirty = SUPPLIER_OPERATIONS.some((op) => (enabled[op] ?? false) !== (supplier.capabilities.find((c) => c.capability_code === op)?.is_supported ?? false));

  async function save() {
    setBusy(true);
    setError(null);
    setSaved(null);
    try {
      const body = SUPPLIER_OPERATIONS.filter((op) => op in enabled).map((op) => ({
        capability_code: op,
        is_supported: enabled[op],
        notes: notes[op] ?? null,
      }));
      onSaved(await apiFetch<Detail>(`/api/v1/admin/suppliers/${supplier.id}/capabilities`, { method: "PUT", json: body }));
      setSaved("Capabilities saved.");
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card flush title="Capabilities" meta="Clients can only call operations switched on here.">
      <ul className="flex flex-col">
        {SUPPLIER_OPERATIONS.map((op) => {
          const on = enabled[op] === true;
          const missing = adapter !== null && on && !adapterOps.has(op);
          return (
            <li key={op} className="flex items-center gap-3 border-t border-line-soft px-5 py-3 first:border-t-0">
              <div className="flex min-w-0 flex-col">
                <span className="font-mono text-[13px] text-ink">{op}</span>
                <span className="text-xs text-ink-subtle">
                  {missing ? <span className="text-warn">The adapter does not implement this yet.</span> : (notes[op] ?? (adapterOps.has(op) ? "Implemented by the adapter" : "Not in the adapter"))}
                </span>
              </div>
              <div className="ml-auto">
                <Switch label={`${op} supported`} checked={on} disabled={!editable} onChange={(v) => setEnabled((prev) => ({ ...prev, [op]: v }))} />
              </div>
            </li>
          );
        })}
      </ul>
      {editable && (dirty || error || saved) ? (
        <div className="flex flex-col gap-2 border-t border-line px-5 py-3">
          <ErrorBanner message={error} />
          <SuccessBanner message={saved} />
          {dirty ? (
            <div className="flex justify-end">
              <Button variant="primary" onClick={() => void save()} disabled={busy}>
                {busy ? "Saving…" : "Save capabilities"}
              </Button>
            </div>
          ) : null}
        </div>
      ) : null}
    </Card>
  );
}

function HostsCard({ supplier, onSaved }: { supplier: Detail; onSaved: (s: Detail) => void }) {
  const { can } = useAuth();
  const editable = can("suppliers.write");
  const [rows, setRows] = useState<AllowedHost[]>(supplier.allowed_hosts);
  const [editing, setEditing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const update = (index: number, patch: Partial<AllowedHost>) => setRows((prev) => prev.map((row, i) => (i === index ? { ...row, ...patch } : row)));

  function startEditing() {
    setRows(supplier.allowed_hosts);
    setError(null);
    setSaved(null);
    setEditing(true);
  }

  function cancel() {
    setRows(supplier.allowed_hosts);
    setError(null);
    setEditing(false);
  }

  async function save() {
    setBusy(true);
    setError(null);
    try {
      const body = rows.filter((r) => r.host.trim()).map((r) => ({ host: r.host.trim(), note: r.note || null }));
      // Saving hosts does not change the supplier's updated_at, so this card is not
      // remounted afterwards: leave edit mode here.
      const next = await apiFetch<Detail>(`/api/v1/admin/suppliers/${supplier.id}/allowed-hosts`, { method: "PUT", json: body });
      onSaved(next);
      setRows(next.allowed_hosts);
      setEditing(false);
      setSaved("Hosts saved.");
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card
      flush
      title="Allowed hosts"
      meta="Base URLs must use one of these hosts. Everything else is blocked."
      action={
        editable && !editing ? (
          <Button size="sm" icon={Pencil} onClick={startEditing}>
            Edit
          </Button>
        ) : null
      }
    >
      {!editing && saved ? (
        <div className="px-5 pb-3">
          <SuccessBanner message={saved} />
        </div>
      ) : null}
      {!editing ? (
        supplier.allowed_hosts.length === 0 ? (
          <p className="px-5 pb-5 text-sm text-warn">No hosts yet. Connections to this supplier cannot get a base URL until one is added.</p>
        ) : (
          <Table
            head={
              <tr>
                <Th>Host</Th>
                <Th>Note</Th>
              </tr>
            }
          >
            {supplier.allowed_hosts.map((h) => (
              <Tr key={h.host}>
                <Td className="font-mono text-xs text-ink">
                  {h.host}
                  {h.host.startsWith("*.") ? (
                    <span className="ml-2">
                      <Badge>sub-domains</Badge>
                    </span>
                  ) : null}
                </Td>
                <Td className="text-ink-subtle">{h.note ?? ""}</Td>
              </Tr>
            ))}
          </Table>
        )
      ) : (
        <div className="flex flex-col gap-3 px-5 pb-5">
          <p className="text-xs text-ink-subtle">
            Host names only, no scheme, port or path. Use <code className="font-mono text-ink-soft">*.example.com</code> for sub-domains.
          </p>
          {rows.map((row, index) => (
            <div key={index} className="grid gap-2 sm:grid-cols-[1fr_1fr_auto]">
              <input aria-label="Host" className={`${inputClass} font-mono`} value={row.host} placeholder="api.supplier.com" onChange={(e) => update(index, { host: e.target.value })} />
              <input aria-label="Note" className={inputClass} value={row.note ?? ""} placeholder="Note (optional)" onChange={(e) => update(index, { note: e.target.value })} />
              <Button variant="ghost" aria-label={`Remove ${row.host || "host"}`} onClick={() => setRows((prev) => prev.filter((_, i) => i !== index))}>
                Remove
              </Button>
            </div>
          ))}
          <ErrorBanner message={error} />
          <div className="flex flex-wrap items-center justify-between gap-2">
            <Button size="sm" icon={Plus} onClick={() => setRows((prev) => [...prev, { host: "", note: null }])}>
              Add host
            </Button>
            <div className="flex gap-2">
              <Button variant="ghost" onClick={cancel} disabled={busy}>
                Cancel
              </Button>
              <Button variant="primary" onClick={() => void save()} disabled={busy}>
                {busy ? "Saving…" : "Save hosts"}
              </Button>
            </div>
          </div>
        </div>
      )}
    </Card>
  );
}

function ContractCard({ adapter, loading, slug }: { adapter: AdapterInfo | null; loading: boolean; slug: string }) {
  if (loading) {
    return (
      <Card title="Adapter contract">
        <Loading rows={3} />
      </Card>
    );
  }
  if (!adapter) {
    return (
      <Card title="Adapter contract">
        <p className="text-sm text-ink-soft">
          No adapter with slug <span className="font-mono text-ink">{slug}</span> is installed in this build. Connections can be configured, but client calls fail
          until the adapter ships.
        </p>
      </Card>
    );
  }
  return (
    <Card flush title="Adapter contract" meta={`${adapter.display_name} · read from code`}>
      <dl className="grid gap-x-6 gap-y-3 px-5 pb-4 text-[13px] sm:grid-cols-[9rem_1fr]">
        <dt className="text-ink-subtle">Auth types</dt>
        <dd className="flex flex-wrap items-center gap-1.5">
          {adapter.auth_types.map((a) => (
            <Badge key={a} tone={a === adapter.default_auth_type ? "accent" : "neutral"}>
              {a}
              {a === adapter.default_auth_type ? " · default" : ""}
            </Badge>
          ))}
        </dd>
        <dt className="text-ink-subtle">Credentials</dt>
        <dd className="flex flex-col gap-1">
          {adapter.credentials.length === 0 ? <span className="text-ink-faint">None</span> : null}
          {adapter.credentials.map((c) => (
            <span key={c.key}>
              <span className="font-mono text-ink">{c.key}</span>
              <span className="ml-2 text-xs text-ink-subtle">{c.description || c.credential_type}</span>
            </span>
          ))}
        </dd>
        {adapter.auth_settings.length ? (
          <>
            <dt className="text-ink-subtle">Connection settings</dt>
            <dd className="flex flex-col gap-1">
              {adapter.auth_settings.map((s) => (
                <span key={s.key}>
                  <span className="font-mono text-ink">{s.key}</span>
                  <span className="ml-2 text-xs text-ink-subtle">
                    {s.label} · {s.required ? "required on each connection" : s.default ? `default ${s.default}` : "optional"}
                  </span>
                </span>
              ))}
            </dd>
          </>
        ) : adapter.auth_config_keys.length ? (
          <>
            <dt className="text-ink-subtle">Auth config keys</dt>
            <dd>
              <Chips items={adapter.auth_config_keys} />
            </dd>
          </>
        ) : null}
        {adapter.notes ? (
          <>
            <dt className="text-ink-subtle">Notes</dt>
            <dd className="text-ink-soft">{adapter.notes}</dd>
          </>
        ) : null}
      </dl>
      <Table
        head={
          <tr>
            <Th>Operation</Th>
            <Th>Method</Th>
            <Th>Default path</Th>
            <Th>Content type</Th>
          </tr>
        }
      >
        {adapter.operations.map((o) => (
          <Tr key={o.operation}>
            <Td className="font-mono text-xs text-ink">{o.operation}</Td>
            <Td className="font-mono text-[11px] text-ink-subtle">{o.http_method}</Td>
            <Td className="font-mono text-xs text-ink-soft">
              {o.default_base_url ? <span className="text-ink-subtle">{o.default_base_url}</span> : null}
              {o.default_path}
            </Td>
            <Td className="text-xs text-ink-subtle">{o.content_type}</Td>
          </Tr>
        ))}
      </Table>
    </Card>
  );
}

function UsageCard({ supplierId }: { supplierId: number }) {
  const { data } = useApi<Paginated<ProfileListItem>>(`/api/v1/admin/profiles${buildQuery({ supplier_id: supplierId, page_size: 100 })}`);
  const byClient = new Map<string, { id: number; total: number; prod: number }>();
  for (const p of data?.items ?? []) {
    const row = byClient.get(p.client_code) ?? { id: p.client_id, total: 0, prod: 0 };
    row.total += 1;
    if (p.environment === "production") row.prod += 1;
    byClient.set(p.client_code, row);
  }
  const ready = (data?.items ?? []).filter((p) => p.readiness.ready).length;
  return (
    <Card title="Usage" meta={data ? `${data.total} connection${data.total === 1 ? "" : "s"} · ${ready} ready` : undefined}>
      {!data ? (
        <Loading rows={3} />
      ) : byClient.size === 0 ? (
        <p className="text-sm text-ink-subtle">No client connects to this supplier yet.</p>
      ) : (
        <ul className="flex flex-col gap-2 text-[13px]">
          {[...byClient.entries()].map(([code, row]) => (
            <li key={code} className="flex items-center gap-2">
              <Link href={`/clients/${row.id}`} className="font-mono text-ink-muted hover:underline">
                {code}
              </Link>
              <span className="ml-auto tabular text-ink-subtle">
                {row.total}
                {row.prod ? <span className="ml-1.5 text-xs text-prod-text">{row.prod} prod</span> : null}
              </span>
            </li>
          ))}
        </ul>
      )}
      {data && data.total > 0 ? (
        <Link href={`/connections`} className="mt-3 inline-block text-xs text-accent-text hover:underline">
          View all connections
        </Link>
      ) : null}
    </Card>
  );
}

function DetailsCard({ supplier, onSaved }: { supplier: Detail; onSaved: (s: Detail) => void }) {
  const { can } = useAuth();
  const editable = can("suppliers.write");
  const [editing, setEditing] = useState(false);
  const [name, setName] = useState(supplier.supplier_name);
  const [description, setDescription] = useState(supplier.description ?? "");
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const dirty = editing && (name.trim() !== supplier.supplier_name || description !== (supplier.description ?? ""));

  function startEditing() {
    // Start from the current saved values, not from an earlier abandoned edit.
    setName(supplier.supplier_name);
    setDescription(supplier.description ?? "");
    setError(null);
    setSaved(null);
    setEditing(true);
  }

  function cancel() {
    setError(null);
    setEditing(false);
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!dirty) return;
    setBusy(true);
    setError(null);
    try {
      onSaved(
        await apiFetch<Detail>(`/api/v1/admin/suppliers/${supplier.id}`, {
          method: "PATCH",
          json: { supplier_name: name, description: description || null },
        }),
      );
      setEditing(false);
      setSaved("Saved.");
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card title="Details" meta={`Created ${formatDate(supplier.created_at)}`}>
      <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
        <Field label="Supplier code" htmlFor="s_code" hint="Fixed once created.">
          <TextInput id="s_code" className="font-mono" value={supplier.supplier_code} disabled readOnly />
        </Field>
        <Field label="Slug" htmlFor="s_slug" hint="Picks the adapter and appears in client URLs.">
          <TextInput id="s_slug" className="font-mono" value={supplier.slug} disabled readOnly />
        </Field>
        <div className="sm:col-span-2">
          <Field label="Supplier name" htmlFor="s_name">
            <TextInput id="s_name" value={editing ? name : supplier.supplier_name} disabled={!editing} onChange={(e) => setName(e.target.value)} required />
          </Field>
        </div>
        <div className="sm:col-span-2">
          <Field label="Description" htmlFor="s_description">
            <TextArea id="s_description" value={editing ? description : (supplier.description ?? "")} disabled={!editing} onChange={(e) => setDescription(e.target.value)} />
          </Field>
        </div>
        <div className="flex flex-col gap-2 empty:hidden sm:col-span-2">
          <ErrorBanner message={error} />
          <SuccessBanner message={saved} />
        </div>
        {editable ? (
          <div className="flex justify-end gap-2 border-t border-line-soft pt-4 sm:col-span-2">
            {editing ? (
              <>
                <Button onClick={cancel} disabled={busy}>
                  Cancel
                </Button>
                {dirty ? (
                  <Button type="submit" variant="primary" disabled={busy || !name.trim()}>
                    {busy ? "Saving…" : "Save changes"}
                  </Button>
                ) : null}
              </>
            ) : (
              <Button icon={Pencil} onClick={startEditing}>
                Edit
              </Button>
            )}
          </div>
        ) : null}
      </form>
    </Card>
  );
}
