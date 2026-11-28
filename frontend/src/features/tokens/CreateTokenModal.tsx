"use client";

import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/Button";
import { ErrorBanner } from "@/components/ui/Feedback";
import { Field, Select, TextInput } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { apiFetch, errorMessage } from "@/lib/api";
import { useApi } from "@/lib/hooks/useApi";
import type { Paginated } from "@/types/api";
import { CLIENT_SCOPES, type TokenCreated } from "@/types/governance";
import type { Client } from "@/types/registry";

export function CreateTokenModal({
  open,
  onClose,
  onCreated,
  fixedClientId,
}: {
  open: boolean;
  onClose: () => void;
  onCreated: (created: TokenCreated) => void;
  fixedClientId?: number;
}) {
  const clients = useApi<Paginated<Client>>(open && !fixedClientId ? "/api/v1/admin/clients?page_size=100&status=active" : null);
  const [clientId, setClientId] = useState(fixedClientId ? String(fixedClientId) : "");
  const [name, setName] = useState("");
  const [environment, setEnvironment] = useState("sandbox");
  const [scopes, setScopes] = useState<string[]>(["connections:read", "ops:availability"]);
  const [expiry, setExpiry] = useState("365");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  function toggle(scope: string) {
    setScopes((prev) => (prev.includes(scope) ? prev.filter((s) => s !== scope) : [...prev, scope]));
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const created = await apiFetch<TokenCreated>(`/api/v1/admin/clients/${clientId}/tokens`, {
        json: {
          token_name: name,
          environment,
          scopes,
          never_expires: expiry === "never",
          expires_in_days: expiry === "never" ? null : Number(expiry),
        },
      });
      setName("");
      onCreated(created);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal open={open} title="New client token" onClose={onClose}>
      <form onSubmit={submit} className="space-y-4">
        {fixedClientId ? null : (
          <Field label="Client" htmlFor="tok_client">
            <Select id="tok_client" required value={clientId} onChange={(e) => setClientId(e.target.value)}>
              <option value="">Select client…</option>
              {clients.data?.items.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.client_code} — {c.client_name}
                </option>
              ))}
            </Select>
          </Field>
        )}
        <Field label="Token name" htmlFor="tok_name" hint="Which application uses it, e.g. Mapping Panel Production.">
          <TextInput id="tok_name" required value={name} onChange={(e) => setName(e.target.value)} />
        </Field>
        <div className="grid grid-cols-2 gap-4">
          <Field label="Environment" htmlFor="tok_env" hint="The token can only reach connections of this environment.">
            <Select id="tok_env" value={environment} onChange={(e) => setEnvironment(e.target.value)}>
              <option value="sandbox">Sandbox</option>
              <option value="production">Production</option>
            </Select>
          </Field>
          <Field label="Expires" htmlFor="tok_exp">
            <Select id="tok_exp" value={expiry} onChange={(e) => setExpiry(e.target.value)}>
              <option value="30">In 30 days</option>
              <option value="90">In 90 days</option>
              <option value="365">In 1 year</option>
              <option value="never">Never (not recommended)</option>
            </Select>
          </Field>
        </div>
        <fieldset>
          <legend className="mb-2 text-xs font-medium text-ink-soft">Scopes</legend>
          <div className="grid grid-cols-2 gap-2">
            {CLIENT_SCOPES.map((s) => (
              <label key={s.value} className="flex items-center gap-2 text-sm text-ink-muted">
                <input type="checkbox" className="size-4 accent-[#5e6ad2]" checked={scopes.includes(s.value)} onChange={() => toggle(s.value)} />
                {s.label}
                <span className="font-mono text-[10px] text-ink-faint">{s.value}</span>
              </label>
            ))}
          </div>
        </fieldset>
        <ErrorBanner message={error} />
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" disabled={busy || !clientId || !name || scopes.length === 0}>
            {busy ? "Issuing…" : "Issue token"}
          </Button>
        </div>
      </form>
    </Modal>
  );
}
