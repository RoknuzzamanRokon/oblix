"use client";

import { useState, type FormEvent } from "react";

import { Card } from "@/components/Card";
import { Button } from "@/components/ui/Button";
import { ErrorBanner, Loading, SuccessBanner } from "@/components/ui/Feedback";
import { Field, Select, TextInput } from "@/components/ui/Field";
import { Table, Td, Th } from "@/components/ui/Table";
import { useAuth } from "@/features/auth/AuthProvider";
import { apiFetch, errorMessage } from "@/lib/api";
import { formatDateTime } from "@/lib/format";
import { useApi } from "@/lib/hooks/useApi";
import { CREDENTIAL_TYPES, type CredentialList } from "@/types/connections";

function guessType(key: string): string {
  return (CREDENTIAL_TYPES as readonly string[]).includes(key) ? key : "secret";
}

export function CredentialsCard({ profileId, version, onChanged }: { profileId: number; version: number; onChanged: () => void }) {
  const { can } = useAuth();
  const url = `/api/v1/admin/profiles/${profileId}/credentials`;
  const { data, error, reload, setData } = useApi<CredentialList>(`${url}?v=${version}`);
  const [key, setKey] = useState("");
  const [value, setValue] = useState("");
  const [type, setType] = useState("secret");
  const [busy, setBusy] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [saved, setSaved] = useState<string | null>(null);

  async function save(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setFormError(null);
    setSaved(null);
    try {
      const result = await apiFetch<CredentialList>(url, {
        method: "PUT",
        json: { credentials: [{ credential_key: key, value, credential_type: type }] },
      });
      setData(result);
      setSaved(`"${key}" saved and encrypted.`);
      setKey("");
      setType("secret");
      onChanged();
    } catch (err) {
      setFormError(errorMessage(err));
    } finally {
      setValue(""); // never keep the secret in component state
      setBusy(false);
    }
  }

  async function remove(credentialKey: string) {
    if (!window.confirm(`Remove credential "${credentialKey}"?`)) return;
    try {
      setData(await apiFetch<CredentialList>(url, { method: "PUT", json: { remove: [credentialKey] } }));
      onChanged();
    } catch (err) {
      setFormError(errorMessage(err));
      reload();
    }
  }

  const editable = can("credentials.write");

  return (
    <Card title="Credentials">
      <p className="mb-3 text-xs text-slate-500">
        Values are encrypted with AES-256-GCM and are never shown again. To change a value, save it again.
      </p>
      <ErrorBanner message={error} />
      {!data ? (
        <Loading />
      ) : (
        <>
          {data.missing_keys.length > 0 ? (
            <p className="mb-3 rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-800">
              Missing required: <span className="font-mono">{data.missing_keys.join(", ")}</span>
            </p>
          ) : null}
          {data.credentials.length > 0 ? (
            <Table
              head={
                <tr>
                  <Th>Key</Th>
                  <Th>Type</Th>
                  <Th>Value</Th>
                  <Th>Updated</Th>
                  <Th />
                </tr>
              }
            >
              {data.credentials.map((c) => (
                <tr key={c.credential_key}>
                  <Td className="font-mono text-xs">
                    {c.credential_key}
                    {data.required_keys.includes(c.credential_key) ? <span className="ml-1 text-core-600">*</span> : null}
                  </Td>
                  <Td className="text-xs text-slate-500">{c.credential_type}</Td>
                  <Td className="font-mono text-slate-400">{c.masked_value}</Td>
                  <Td className="text-xs text-slate-500">
                    {formatDateTime(c.updated_at)}
                    <span className="ml-1 text-slate-400">({c.encryption_key_version})</span>
                  </Td>
                  <Td className="text-right">
                    {editable ? (
                      <Button variant="ghost" onClick={() => void remove(c.credential_key)}>
                        Remove
                      </Button>
                    ) : null}
                  </Td>
                </tr>
              ))}
            </Table>
          ) : (
            <p className="text-sm text-slate-500">No credentials stored yet.</p>
          )}
        </>
      )}

      {editable ? (
        <form onSubmit={save} className="mt-4 grid gap-3 border-t border-slate-100 pt-4 sm:grid-cols-[1fr_1fr_10rem_auto] sm:items-end" autoComplete="off">
          <Field label="Key" htmlFor="cred_key">
            <TextInput
              id="cred_key"
              list="cred_key_options"
              value={key}
              onChange={(e) => {
                setKey(e.target.value);
                setType(guessType(e.target.value.toLowerCase()));
              }}
              placeholder="password"
              required
            />
            <datalist id="cred_key_options">
              {data?.required_keys.map((k) => <option key={k} value={k} />)}
            </datalist>
          </Field>
          <Field label="Value" htmlFor="cred_value">
            <TextInput id="cred_value" type="password" autoComplete="new-password" value={value} onChange={(e) => setValue(e.target.value)} required />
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
          <Button type="submit" disabled={busy || !key || !value}>
            {busy ? "Saving…" : "Save"}
          </Button>
          <div className="space-y-2 sm:col-span-4">
            <ErrorBanner message={formError} />
            <SuccessBanner message={saved} />
          </div>
        </form>
      ) : null}
    </Card>
  );
}
