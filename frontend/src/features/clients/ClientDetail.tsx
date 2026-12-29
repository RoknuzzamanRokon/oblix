"use client";

import { Activity, FlaskConical, KeyRound, Pencil, Plus } from "lucide-react";
import { useState, type FormEvent } from "react";

import { Card } from "@/components/Card";
import { PageHeader } from "@/components/PageHeader";
import { Status } from "@/components/StatusPill";
import { Columns, PageFrame } from "@/components/shell/PageFrame";
import { Button, ButtonLink } from "@/components/ui/Button";
import { EmptyState, ErrorBanner, Loading, SuccessBanner } from "@/components/ui/Feedback";
import { Field, Select, TextArea, TextInput } from "@/components/ui/Field";
import { Pagination } from "@/components/ui/Pagination";
import { Switch } from "@/components/ui/Switch";
import { ActivityFeed } from "@/features/ActivityFeed";
import { useAuth } from "@/features/auth/AuthProvider";
import { RequirePermission } from "@/features/auth/RequirePermission";
import { DeleteClientCard } from "@/features/clients/DeleteClientCard";
import { ConnectionTable } from "@/features/connections/ConnectionsScreen";
import { CreateConnectionModal } from "@/features/connections/CreateConnectionModal";
import { CreateTokenModal } from "@/features/tokens/CreateTokenModal";
import { RawTokenModal } from "@/features/tokens/RawTokenModal";
import { TokenTable, useTokenActions } from "@/features/tokens/TokenTable";
import { apiFetch, errorMessage } from "@/lib/api";
import { formatDate, formatRelative } from "@/lib/format";
import { buildQuery, useApi } from "@/lib/hooks/useApi";
import type { Paginated } from "@/types/api";
import type { ProfileListItem } from "@/types/connections";
import type { Token } from "@/types/governance";
import type { Client, ClientStatus } from "@/types/registry";

export function ClientDetail({ id }: { id: string }) {
  const { can } = useAuth();
  const { data: client, error, loading, setData } = useApi<Client>(`/api/v1/admin/clients/${encodeURIComponent(id)}`);
  const [newConnection, setNewConnection] = useState(false);
  const [newToken, setNewToken] = useState(false);
  const [tokenVersion, setTokenVersion] = useState(0);

  if (loading && !client) {
    return (
      <PageFrame crumbs={[{ label: "Clients", href: "/clients" }, { label: "…" }]}>
        <Loading rows={8} />
      </PageFrame>
    );
  }
  if (error || !client) {
    return (
      <PageFrame crumbs={[{ label: "Clients", href: "/clients" }, { label: "Not found" }]}>
        <ErrorBanner message={error ?? "Client not found."} />
      </PageFrame>
    );
  }

  return (
    <PageFrame
      crumbs={[
        { label: "Clients", href: "/clients" },
        { label: client.client_code, mono: true },
      ]}
      actions={
        <>
          <ButtonLink href={`/playground?client=${client.id}`} icon={FlaskConical}>
            Playground
          </ButtonLink>
          <ButtonLink href={`/traffic?client=${client.id}`} icon={Activity}>
            Live traffic
          </ButtonLink>
          {can("tokens.write") && client.status === "active" ? (
            <Button icon={KeyRound} onClick={() => setNewToken(true)}>
              Issue token
            </Button>
          ) : null}
          {can("profiles.write") && client.status === "active" ? (
            <Button variant="primary" icon={Plus} onClick={() => setNewConnection(true)}>
              New connection
            </Button>
          ) : null}
        </>
      }
    >
      <PageHeader
        title={client.client_name}
        meta={
          <>
            <Status value={client.status} />
            <span className="font-mono">{client.client_code}</span>
            <span>Created {formatDate(client.created_at)}</span>
          </>
        }
      />
      {client.status !== "active" ? (
        <p className="rounded-lg border border-warn/25 bg-warn/10 px-4 py-2.5 text-[13px] text-warn">
          This client is {client.status}. Every OBLIX client API call with its tokens is refused until it is active again.
        </p>
      ) : null}
      <Columns
        main={
          <>
            <ClientConnections clientId={client.id} />
            {can("tokens.read") ? <ClientTokens clientId={client.id} version={tokenVersion} /> : null}
            <DetailsCard client={client} onSaved={setData} />
            {can("clients.delete") ? <DeleteClientCard client={client} /> : null}
          </>
        }
        side={
          <>
            <SummaryCard client={client} />
            <RequirePermission permission="audit.read">
              <ActivityFeed title="Activity" clientId={client.id} limit={8} />
            </RequirePermission>
          </>
        }
      />
      <CreateConnectionModal open={newConnection} fixedClientId={client.id} onClose={() => setNewConnection(false)} />
      <IssueToken
        open={newToken}
        clientId={client.id}
        onClose={() => setNewToken(false)}
        onIssued={() => {
          setNewToken(false);
          setTokenVersion((v) => v + 1);
        }}
      />
    </PageFrame>
  );
}

function IssueToken({ open, clientId, onClose, onIssued }: { open: boolean; clientId: number; onClose: () => void; onIssued: () => void }) {
  const [created, setCreated] = useState<Parameters<typeof RawTokenModal>[0]["created"]>(null);
  return (
    <>
      <CreateTokenModal
        open={open}
        fixedClientId={clientId}
        onClose={onClose}
        onCreated={(c) => {
          setCreated(c);
          onIssued();
        }}
      />
      <RawTokenModal created={created} onClose={() => setCreated(null)} />
    </>
  );
}

function ClientConnections({ clientId }: { clientId: number }) {
  const [page, setPage] = useState(1);
  const { data, error, loading } = useApi<Paginated<ProfileListItem>>(
    `/api/v1/admin/profiles${buildQuery({ client_id: clientId, page, page_size: 10 })}`,
  );
  return (
    <Card flush title="Connections" meta={data ? `${data.total}` : undefined}>
      <div className="px-5 empty:hidden">
        <ErrorBanner message={error} />
      </div>
      {loading && !data ? <Loading rows={3} /> : null}
      {data && data.items.length === 0 ? (
        <EmptyState title="No connections yet">Add a connection so this client can reach a supplier through OBLIX.</EmptyState>
      ) : null}
      {data && data.items.length > 0 ? (
        <>
          <ConnectionTable items={data.items} showClient={false} />
          <Pagination page={data.page} pageSize={data.page_size} total={data.total} onPage={setPage} />
        </>
      ) : null}
    </Card>
  );
}

function ClientTokens({ clientId, version }: { clientId: number; version: number }) {
  const { can } = useAuth();
  const [all, setAll] = useState(false);
  const [page, setPage] = useState(1);
  const { data, error, loading, reload } = useApi<Paginated<Token>>(
    `/api/v1/admin/clients/${clientId}/tokens${buildQuery({ active_only: String(!all), page, page_size: 10, v: version })}`,
  );
  const actions = useTokenActions(reload);
  return (
    <Card
      flush
      title="API tokens"
      meta="The raw token is shown once, when it is issued."
      action={
        <label className="flex items-center gap-2 text-xs text-ink-subtle">
          <Switch
            checked={all}
            onChange={(v) => {
              setAll(v);
              setPage(1);
            }}
            label="Show revoked and expired"
          />
          Show revoked
        </label>
      }
    >
      <div className="px-5 empty:hidden">
        <ErrorBanner message={error ?? actions.error} />
      </div>
      {loading && !data ? <Loading rows={3} /> : null}
      {data && data.items.length === 0 ? (
        <EmptyState title={all ? "No tokens" : "No active tokens"}>Issue one token per consuming application, so each can be revoked alone.</EmptyState>
      ) : null}
      {data && data.items.length > 0 ? (
        <>
          <TokenTable items={data.items} showClient={false} editable={can("tokens.write")} onRotate={(t) => void actions.rotate(t)} onRevoke={(t) => void actions.revoke(t)} />
          <Pagination page={data.page} pageSize={data.page_size} total={data.total} onPage={setPage} />
        </>
      ) : null}
      <RawTokenModal created={actions.created} onClose={() => actions.setCreated(null)} />
    </Card>
  );
}

function SummaryCard({ client }: { client: Client }) {
  const { can } = useAuth();
  const profiles = useApi<Paginated<ProfileListItem>>(`/api/v1/admin/profiles${buildQuery({ client_id: client.id, page_size: 100 })}`);
  const tokens = useApi<Paginated<Token>>(
    can("tokens.read") ? `/api/v1/admin/clients/${client.id}/tokens${buildQuery({ active_only: "true", page_size: 100 })}` : null,
  );
  const items = profiles.data?.items ?? [];
  const ready = items.filter((p) => p.readiness.ready).length;
  const suppliers = new Set(items.map((p) => p.supplier_code)).size;
  const lastUsed = (tokens.data?.items ?? []).map((t) => t.last_used_at).filter((v): v is string => Boolean(v)).sort().at(-1);

  const rows: [string, string][] = [
    ["Connections", profiles.data ? `${items.length}` : "…"],
    ["Ready", profiles.data ? `${ready} of ${items.length}` : "…"],
    ["Suppliers", profiles.data ? `${suppliers}` : "…"],
    ["Production", profiles.data ? `${items.filter((p) => p.environment === "production").length}` : "…"],
  ];
  if (can("tokens.read")) {
    rows.push(["Active tokens", tokens.data ? `${tokens.data.total}` : "…"]);
    rows.push(["Last API use", tokens.data ? (lastUsed ? formatRelative(lastUsed) : "Never") : "…"]);
  }
  rows.push(["Updated", formatRelative(client.updated_at)]);

  return (
    <Card title="Summary">
      <dl className="flex flex-col gap-2.5 text-[13px]">
        {rows.map(([k, v]) => (
          <div key={k} className="flex items-center justify-between gap-4">
            <dt className="text-ink-subtle">{k}</dt>
            <dd className="tabular text-ink-muted">{v}</dd>
          </div>
        ))}
      </dl>
    </Card>
  );
}

/** Read-only until "Edit"; "Save changes" appears only once something differs. */
function DetailsCard({ client, onSaved }: { client: Client; onSaved: (c: Client) => void }) {
  const { can } = useAuth();
  const editable = can("clients.write");
  const [editing, setEditing] = useState(false);
  const [name, setName] = useState(client.client_name);
  const [description, setDescription] = useState(client.description ?? "");
  const [status, setStatus] = useState<ClientStatus>(client.status);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const dirty = editing && (name.trim() !== client.client_name || description !== (client.description ?? "") || status !== client.status);

  function startEditing() {
    // Start from the current saved values, not from an earlier abandoned edit.
    setName(client.client_name);
    setDescription(client.description ?? "");
    setStatus(client.status);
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
    if (status !== client.status && status !== "active" && !window.confirm(`Set ${client.client_code} to ${status}? All its tokens stop working immediately.`)) return;
    setBusy(true);
    setError(null);
    try {
      onSaved(
        await apiFetch<Client>(`/api/v1/admin/clients/${client.id}`, {
          method: "PATCH",
          json: { client_name: name, description: description || null, status },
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
    <Card title="Details">
      <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
        <Field label="Client code" htmlFor="code" hint="Fixed once created.">
          <TextInput id="code" className="font-mono" value={client.client_code} disabled readOnly />
        </Field>
        <Field label="Status" htmlFor="status" hint="Suspended or disabled clients cannot call OBLIX.">
          <Select id="status" value={editing ? status : client.status} disabled={!editing} onChange={(e) => setStatus(e.target.value as ClientStatus)}>
            <option value="active">Active</option>
            <option value="suspended">Suspended</option>
            <option value="disabled">Disabled</option>
          </Select>
        </Field>
        <div className="sm:col-span-2">
          <Field label="Client name" htmlFor="name">
            <TextInput id="name" value={editing ? name : client.client_name} disabled={!editing} onChange={(e) => setName(e.target.value)} required />
          </Field>
        </div>
        <div className="sm:col-span-2">
          <Field label="Description" htmlFor="description">
            <TextArea id="description" value={editing ? description : (client.description ?? "")} disabled={!editing} onChange={(e) => setDescription(e.target.value)} />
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
