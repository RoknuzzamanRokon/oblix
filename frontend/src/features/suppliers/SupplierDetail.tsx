"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";

import { Card } from "@/components/Card";
import { PageHeader } from "@/components/PageHeader";
import { Status } from "@/components/StatusPill";
import { Button } from "@/components/ui/Button";
import { ErrorBanner, Loading, SuccessBanner } from "@/components/ui/Feedback";
import { Field, Select, TextArea, TextInput, inputClass } from "@/components/ui/Field";
import { useAuth } from "@/features/auth/AuthProvider";
import { apiFetch, errorMessage } from "@/lib/api";
import { formatDateTime } from "@/lib/format";
import { useApi } from "@/lib/hooks/useApi";
import { SUPPLIER_OPERATIONS, type AllowedHost, type SupplierDetail as Detail, type SupplierStatus } from "@/types/registry";

export function SupplierDetail({ id }: { id: string }) {
  const { data: supplier, error, loading, setData } = useApi<Detail>(`/api/v1/admin/suppliers/${encodeURIComponent(id)}`);

  if (loading && !supplier) return <Loading />;
  if (error || !supplier) return <ErrorBanner message={error ?? "Supplier not found."} />;

  return (
    <>
      <PageHeader
        title={supplier.supplier_name}
        description={`Supplier ${supplier.supplier_code} · slug ${supplier.slug}`}
        actions={
          <Link href="/suppliers" className="text-sm text-slate-500 hover:text-slate-800">
            ← All suppliers
          </Link>
        }
      />
      <div className="grid gap-6 lg:grid-cols-2">
        <SupplierInfoForm key={`info-${supplier.updated_at}`} supplier={supplier} onSaved={setData} />
        <CapabilitiesEditor key={`cap-${supplier.updated_at}-${supplier.capabilities.length}`} supplier={supplier} onSaved={setData} />
        <div className="lg:col-span-2">
          <AllowedHostsEditor key={`hosts-${supplier.allowed_hosts.map((h) => h.host).join(",")}`} supplier={supplier} onSaved={setData} />
        </div>
      </div>
    </>
  );
}

function SupplierInfoForm({ supplier, onSaved }: { supplier: Detail; onSaved: (s: Detail) => void }) {
  const { can } = useAuth();
  const editable = can("suppliers.write");
  const [name, setName] = useState(supplier.supplier_name);
  const [description, setDescription] = useState(supplier.description ?? "");
  const [status, setStatus] = useState<SupplierStatus>(supplier.status);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    setSaved(null);
    try {
      onSaved(
        await apiFetch<Detail>(`/api/v1/admin/suppliers/${supplier.id}`, {
          method: "PATCH",
          json: { supplier_name: name, description: description || null, status },
        }),
      );
      setSaved("Saved.");
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card title="Details">
      <form onSubmit={submit} className="space-y-4">
        <Field label="Supplier name" htmlFor="name">
          <TextInput id="name" value={name} disabled={!editable} onChange={(e) => setName(e.target.value)} required />
        </Field>
        <Field label="Description" htmlFor="description">
          <TextArea id="description" value={description} disabled={!editable} onChange={(e) => setDescription(e.target.value)} />
        </Field>
        <Field label="Status" htmlFor="status" hint="A disabled supplier blocks every client connection that uses it.">
          <Select id="status" value={status} disabled={!editable} onChange={(e) => setStatus(e.target.value as SupplierStatus)}>
            <option value="active">Active</option>
            <option value="disabled">Disabled</option>
          </Select>
        </Field>
        <div className="flex items-center justify-between text-xs text-slate-500">
          <span>
            Current: <Status value={supplier.status} />
          </span>
          <span>Updated {formatDateTime(supplier.updated_at)}</span>
        </div>
        <ErrorBanner message={error} />
        <SuccessBanner message={saved} />
        {editable ? (
          <div className="flex justify-end">
            <Button type="submit" disabled={busy || !name.trim()}>
              {busy ? "Saving…" : "Save changes"}
            </Button>
          </div>
        ) : null}
      </form>
    </Card>
  );
}

function CapabilitiesEditor({ supplier, onSaved }: { supplier: Detail; onSaved: (s: Detail) => void }) {
  const { can } = useAuth();
  const editable = can("suppliers.write");
  const initial = Object.fromEntries(supplier.capabilities.map((c) => [c.capability_code, c.is_supported]));
  const [enabled, setEnabled] = useState<Record<string, boolean>>(initial);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function save() {
    setBusy(true);
    setError(null);
    setSaved(null);
    try {
      const body = SUPPLIER_OPERATIONS.filter((op) => op in enabled).map((op) => ({
        capability_code: op,
        is_supported: enabled[op],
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
    <Card title="Capabilities">
      <p className="mb-3 text-xs text-slate-500">Operations this integration supports. Unsupported operations are rejected before any supplier call.</p>
      <ul className="divide-y divide-slate-100 rounded-md border border-slate-200">
        {SUPPLIER_OPERATIONS.map((op) => (
          <li key={op} className="flex items-center justify-between px-3 py-2 text-sm">
            <span className="font-mono">{op}</span>
            <label className="flex items-center gap-2 text-slate-600">
              <input
                type="checkbox"
                className="size-4 accent-core-600"
                disabled={!editable}
                checked={enabled[op] === true}
                onChange={(e) => setEnabled((prev) => ({ ...prev, [op]: e.target.checked }))}
              />
              supported
            </label>
          </li>
        ))}
      </ul>
      <div className="mt-3 space-y-2">
        <ErrorBanner message={error} />
        <SuccessBanner message={saved} />
      </div>
      {editable ? (
        <div className="mt-3 flex justify-end">
          <Button onClick={() => void save()} disabled={busy}>
            {busy ? "Saving…" : "Save capabilities"}
          </Button>
        </div>
      ) : null}
    </Card>
  );
}

function AllowedHostsEditor({ supplier, onSaved }: { supplier: Detail; onSaved: (s: Detail) => void }) {
  const { can } = useAuth();
  const editable = can("suppliers.write");
  const [rows, setRows] = useState<AllowedHost[]>(supplier.allowed_hosts);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  function update(index: number, patch: Partial<AllowedHost>) {
    setRows((prev) => prev.map((row, i) => (i === index ? { ...row, ...patch } : row)));
  }

  async function save() {
    setBusy(true);
    setError(null);
    setSaved(null);
    try {
      const body = rows.filter((r) => r.host.trim()).map((r) => ({ host: r.host.trim(), note: r.note || null }));
      onSaved(await apiFetch<Detail>(`/api/v1/admin/suppliers/${supplier.id}/allowed-hosts`, { method: "PUT", json: body }));
      setSaved("Allowed hosts saved.");
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card title="Allowed hosts">
      <p className="mb-3 text-xs text-slate-500">
        Connection base URLs for this supplier must use one of these host names (SSRF protection). Use{" "}
        <code className="font-mono">*.example.com</code> for sub-domains. No scheme, port or path.
      </p>
      <div className="space-y-2">
        {rows.length === 0 ? <p className="text-sm text-slate-500">No hosts yet — connections cannot be configured until one is added.</p> : null}
        {rows.map((row, index) => (
          <div key={index} className="flex gap-2">
            <input
              aria-label="Host"
              className={`${inputClass} font-mono`}
              value={row.host}
              disabled={!editable}
              placeholder="api.supplier.com"
              onChange={(e) => update(index, { host: e.target.value })}
            />
            <input
              aria-label="Note"
              className={inputClass}
              value={row.note ?? ""}
              disabled={!editable}
              placeholder="Note (optional)"
              onChange={(e) => update(index, { note: e.target.value })}
            />
            {editable ? (
              <Button variant="ghost" aria-label="Remove host" onClick={() => setRows((prev) => prev.filter((_, i) => i !== index))}>
                Remove
              </Button>
            ) : null}
          </div>
        ))}
      </div>
      <div className="mt-3 space-y-2">
        <ErrorBanner message={error} />
        <SuccessBanner message={saved} />
      </div>
      {editable ? (
        <div className="mt-3 flex justify-between">
          <Button variant="secondary" onClick={() => setRows((prev) => [...prev, { host: "", note: null }])}>
            Add host
          </Button>
          <Button onClick={() => void save()} disabled={busy}>
            {busy ? "Saving…" : "Save hosts"}
          </Button>
        </div>
      ) : null}
    </Card>
  );
}
