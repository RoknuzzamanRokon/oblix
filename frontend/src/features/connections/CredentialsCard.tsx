"use client";

import { KeyRound, Plus } from "lucide-react";
import { useState, type FormEvent } from "react";

import { Card } from "@/components/Card";
import { Badge, StatusPill } from "@/components/StatusPill";
import { Button } from "@/components/ui/Button";
import { ErrorBanner, Loading } from "@/components/ui/Feedback";
import { Field, Select, TextInput } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { Table, Td, Th, Tr } from "@/components/ui/Table";
import { useAuth } from "@/features/auth/AuthProvider";
import { apiFetch, errorMessage } from "@/lib/api";
import { formatRelative } from "@/lib/format";
import { useApi } from "@/lib/hooks/useApi";
import { CREDENTIAL_TYPES, type CredentialList } from "@/types/connections";

function guessType(key: string): string {
  const k = key.toLowerCase();
  return (CREDENTIAL_TYPES as readonly string[]).includes(k) ? k : "secret";
}

type Target = { key: string; fixedKey: boolean; type: string };

export function CredentialsCard({ profileId, version, onChanged }: { profileId: number; version: number; onChanged: () => void }) {
  const { can } = useAuth();
  const editable = can("credentials.write");
  const url = `/api/v1/admin/profiles/${profileId}/credentials`;
  const { data, error, reload, setData } = useApi<CredentialList>(`${url}?v=${version}`);
  const [target, setTarget] = useState<Target | null>(null);
  const [key, setKey] = useState("");
  const [type, setType] = useState("secret");
  const [value, setValue] = useState("");
  const [busy, setBusy] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  function open(t: Target) {
    setTarget(t);
    setKey(t.key);
    setType(t.type);
    setValue("");
    setFormError(null);
  }

  function close() {
    setTarget(null);
    setValue("");
  }

  async function save(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setFormError(null);
    try {
      setData(
        await apiFetch<CredentialList>(url, {
          method: "PUT",
          json: { credentials: [{ credential_key: key.trim(), value, credential_type: type }] },
        }),
      );
      close();
      onChanged();
    } catch (err) {
      setFormError(errorMessage(err));
    } finally {
      setValue(""); // never keep the secret in component state
      setBusy(false);
    }
  }

  async function remove(credentialKey: string) {
    if (!window.confirm(`Remove credential "${credentialKey}"? Calls that need it will fail until it is set again.`)) return;
    setActionError(null);
    try {
      setData(await apiFetch<CredentialList>(url, { method: "PUT", json: { remove: [credentialKey] } }));
      onChanged();
    } catch (err) {
      setActionError(errorMessage(err));
      reload();
    }
  }

  const missing = data?.missing_keys ?? [];
  const keyVersion = data?.credentials[0]?.encryption_key_version;

  return (
    <Card
      flush
      title="Credentials"
      meta={keyVersion ? `AES-256-GCM · key ${keyVersion}` : "AES-256-GCM"}
      action={
        editable ? (
          <Button size="sm" icon={Plus} onClick={() => open({ key: "", fixedKey: false, type: "secret" })}>
            Add
          </Button>
        ) : null
      }
    >
      <div className="flex flex-col gap-3 px-5 pb-1 empty:hidden">
        <ErrorBanner message={error ?? actionError} />
      </div>
      {!data ? (
        <div className="p-5">
          <Loading />
        </div>
      ) : data.credentials.length === 0 && missing.length === 0 ? (
        <p className="px-5 pb-5 text-sm text-ink-subtle">No credentials stored yet. The adapter does not require any.</p>
      ) : (
        <Table
          head={
            <tr>
              <Th>Key</Th>
              <Th>Type</Th>
              <Th>Value</Th>
              <Th>Rotated</Th>
              <Th />
            </tr>
          }
        >
          {missing.map((k) => (
            <Tr key={`missing-${k}`} highlight>
              <Td className="font-mono text-xs text-ink">
                {k} <span className="text-accent-text">*</span>
              </Td>
              <Td className="text-xs text-ink-subtle">{guessType(k)}</Td>
              <Td>
                <StatusPill tone="warn">Missing</StatusPill>
              </Td>
              <Td className="text-xs text-ink-faint">—</Td>
              <Td className="text-right">
                {editable ? (
                  <Button size="sm" variant="primary" icon={KeyRound} onClick={() => open({ key: k, fixedKey: true, type: guessType(k) })}>
                    Set value
                  </Button>
                ) : null}
              </Td>
            </Tr>
          ))}
          {data.credentials.map((c) => (
            <Tr key={c.credential_key}>
              <Td className="font-mono text-xs text-ink">
                {c.credential_key}
                {data.required_keys.includes(c.credential_key) ? <span className="ml-1 text-accent-text">*</span> : null}
              </Td>
              <Td className="text-xs text-ink-subtle">{c.credential_type}</Td>
              <Td className="font-mono text-xs tracking-wider text-ink-faint">{c.masked_value}</Td>
              <Td className="text-xs text-ink-subtle">
                {formatRelative(c.last_rotated_at ?? c.updated_at)}
                {c.expires_at ? <span className="ml-2"><Badge>expires {formatRelative(c.expires_at)}</Badge></span> : null}
              </Td>
              <Td className="text-right whitespace-nowrap">
                {editable ? (
                  <>
                    <Button size="sm" variant="ghost" onClick={() => open({ key: c.credential_key, fixedKey: true, type: c.credential_type })}>
                      Replace
                    </Button>
                    <Button size="sm" variant="ghost" onClick={() => void remove(c.credential_key)}>
                      Remove
                    </Button>
                  </>
                ) : null}
              </Td>
            </Tr>
          ))}
        </Table>
      )}
      <p className="border-t border-line-soft px-5 py-3 text-xs text-ink-faint">
        Values are encrypted at rest and never shown again. To change one, replace it.
      </p>

      <Modal
        open={target !== null}
        onClose={close}
        title={target?.fixedKey ? `Set ${target.key}` : "Add credential"}
        description="The value is encrypted as soon as it reaches the server and cannot be read back."
      >
        <form onSubmit={save} className="flex flex-col gap-4" autoComplete="off">
          {!target?.fixedKey ? (
            <div className="grid gap-4 sm:grid-cols-[1fr_10rem]">
              <Field label="Key" htmlFor="cred_key">
                <TextInput
                  id="cred_key"
                  className="font-mono"
                  list="cred_key_options"
                  value={key}
                  onChange={(e) => {
                    setKey(e.target.value);
                    setType(guessType(e.target.value));
                  }}
                  placeholder="api_key"
                  required
                />
                <datalist id="cred_key_options">
                  {data?.required_keys.map((k) => <option key={k} value={k} />)}
                </datalist>
              </Field>
              <Field label="Type" htmlFor="cred_type">
                <Select id="cred_type" value={type} onChange={(e) => setType(e.target.value)}>
                  {CREDENTIAL_TYPES.map((t) => (
                    <option key={t} value={t}>
                      {t}
                    </option>
                  ))}
                </Select>
              </Field>
            </div>
          ) : null}
          <Field label="Value" htmlFor="cred_value">
            <TextInput
              id="cred_value"
              type="password"
              autoComplete="new-password"
              className="font-mono"
              value={value}
              onChange={(e) => setValue(e.target.value)}
              autoFocus
              required
            />
          </Field>
          <ErrorBanner message={formError} />
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={close}>
              Cancel
            </Button>
            <Button type="submit" variant="primary" disabled={busy || !key.trim() || !value}>
              {busy ? "Encrypting…" : "Save value"}
            </Button>
          </div>
        </form>
      </Modal>
    </Card>
  );
}
