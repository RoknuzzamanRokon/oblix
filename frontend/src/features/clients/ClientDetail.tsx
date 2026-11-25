"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";

import { Card } from "@/components/Card";
import { PageHeader } from "@/components/PageHeader";
import { Status } from "@/components/StatusPill";
import { Button } from "@/components/ui/Button";
import { ErrorBanner, Loading, SuccessBanner } from "@/components/ui/Feedback";
import { Field, Select, TextArea, TextInput } from "@/components/ui/Field";
import { useAuth } from "@/features/auth/AuthProvider";
import { ConnectionList } from "@/features/connections/ConnectionList";
import { TokenList } from "@/features/tokens/TokenList";
import { apiFetch, errorMessage } from "@/lib/api";
import { formatDateTime } from "@/lib/format";
import { useApi } from "@/lib/hooks/useApi";
import type { Client, ClientStatus } from "@/types/registry";

export function ClientDetail({ id }: { id: string }) {
  const { can } = useAuth();
  const { data: client, error, loading, setData } = useApi<Client>(`/api/v1/admin/clients/${encodeURIComponent(id)}`);

  if (loading && !client) return <Loading />;
  if (error || !client) return <ErrorBanner message={error ?? "Client not found."} />;

  return (
    <>
      <PageHeader
        title={client.client_name}
        description={`Client ${client.client_code}`}
        actions={
          <Link href="/clients" className="text-sm text-slate-500 hover:text-slate-800">
            ← All clients
          </Link>
        }
      />
      <div className="grid gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <ClientEditForm key={client.updated_at} client={client} onSaved={setData} />
        </div>
        <Card title="Summary">
          <dl className="space-y-3 text-sm">
            <div className="flex justify-between">
              <dt className="text-slate-500">Code</dt>
              <dd className="font-mono">{client.client_code}</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-slate-500">Status</dt>
              <dd>
                <Status value={client.status} />
              </dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-slate-500">Created</dt>
              <dd>{formatDateTime(client.created_at)}</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-slate-500">Updated</dt>
              <dd>{formatDateTime(client.updated_at)}</dd>
            </div>
          </dl>
        </Card>
      </div>
      <section className="mt-8">
        <h2 className="mb-3 text-base font-semibold text-slate-900">Connections</h2>
        <ConnectionList clientId={client.id} />
      </section>
      {can("tokens.read") ? (
        <section className="mt-8">
          <h2 className="mb-3 text-base font-semibold text-slate-900">API tokens</h2>
          <TokenList clientId={client.id} />
        </section>
      ) : null}
    </>
  );
}

function ClientEditForm({ client, onSaved }: { client: Client; onSaved: (c: Client) => void }) {
  const { can } = useAuth();
  const editable = can("clients.write");
  const [name, setName] = useState(client.client_name);
  const [description, setDescription] = useState(client.description ?? "");
  const [status, setStatus] = useState<ClientStatus>(client.status);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    setSaved(null);
    try {
      const updated = await apiFetch<Client>(`/api/v1/admin/clients/${client.id}`, {
        method: "PATCH",
        json: { client_name: name, description: description || null, status },
      });
      onSaved(updated);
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
        <Field label="Client name" htmlFor="name">
          <TextInput id="name" value={name} disabled={!editable} onChange={(e) => setName(e.target.value)} required />
        </Field>
        <Field label="Description" htmlFor="description">
          <TextArea id="description" value={description} disabled={!editable} onChange={(e) => setDescription(e.target.value)} />
        </Field>
        <Field
          label="Status"
          htmlFor="status"
          hint="Suspended or disabled clients cannot use any OBLIX client API."
        >
          <Select id="status" value={status} disabled={!editable} onChange={(e) => setStatus(e.target.value as ClientStatus)}>
            <option value="active">Active</option>
            <option value="suspended">Suspended</option>
            <option value="disabled">Disabled</option>
          </Select>
        </Field>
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
