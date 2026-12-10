"use client";

import { Check } from "lucide-react";
import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/Button";
import { ErrorBanner } from "@/components/ui/Feedback";
import { Field, Select, TextInput } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { rememberIssuedToken } from "@/features/tokens/issuedTokens";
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
      rememberIssuedToken(created);
      setName("");
      onCreated(created);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal open={open} title="Issue client token" description="One token per consuming application, so each can be revoked alone." onClose={onClose}>
      <form onSubmit={submit} className="flex flex-col gap-4">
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
        <div className="grid gap-4 sm:grid-cols-2">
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
        <fieldset className="flex flex-col gap-2">
          <legend className="mb-1 text-xs font-medium text-ink-soft">Scopes</legend>
          <p className="mb-1 text-xs text-ink-subtle">Click to select. The token can call only the operations ticked here, and they cannot be changed later.</p>
          <div className="flex flex-wrap gap-1.5">
            {CLIENT_SCOPES.map((s) => {
              const on = scopes.includes(s.value);
              return (
                <button
                  key={s.value}
                  type="button"
                  aria-pressed={on}
                  onClick={() => toggle(s.value)}
                  className={`flex items-start gap-2 rounded-lg border px-2.5 py-1.5 text-left transition-colors ${
                    on ? "border-accent bg-accent-tint text-ink" : "border-line-field bg-raised text-ink-subtle hover:text-ink-muted"
                  }`}
                >
                  <span
                    aria-hidden
                    className={`mt-0.5 flex size-3.5 shrink-0 items-center justify-center rounded border ${on ? "border-accent bg-accent text-white" : "border-line-strong"}`}
                  >
                    {on ? <Check size={10} strokeWidth={3} /> : null}
                  </span>
                  <span className="flex flex-col">
                    <span className="text-[13px]">{s.label}</span>
                    <span className="font-mono text-[10px] text-ink-faint">{s.value}</span>
                  </span>
                </button>
              );
            })}
          </div>
        </fieldset>
        <ErrorBanner message={error} />
        <div className="flex justify-end gap-2">
          <Button variant="ghost" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" variant="primary" disabled={busy || !clientId || !name || scopes.length === 0}>
            {busy ? "Issuing…" : "Issue token"}
          </Button>
        </div>
      </form>
    </Modal>
  );
}
