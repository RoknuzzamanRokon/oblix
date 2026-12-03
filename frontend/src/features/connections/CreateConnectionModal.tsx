"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/Button";
import { ErrorBanner } from "@/components/ui/Feedback";
import { Field, Select, TextInput } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { AuthSettingField, settingsOk, settingValues } from "@/features/connections/AuthSettingsFields";
import { NationalityField, nationalityOk } from "@/features/connections/NationalityField";
import { apiFetch, errorMessage } from "@/lib/api";
import { useApi } from "@/lib/hooks/useApi";
import type { Paginated } from "@/types/api";
import type { Environment, Profile } from "@/types/connections";
import type { AdapterInfo, Client, Supplier } from "@/types/registry";

export function CreateConnectionModal({
  open,
  onClose,
  fixedClientId,
}: {
  open: boolean;
  onClose: () => void;
  fixedClientId?: number;
}) {
  const router = useRouter();
  const clients = useApi<Paginated<Client>>(open ? "/api/v1/admin/clients?page_size=100&status=active" : null);
  const suppliers = useApi<Paginated<Supplier>>(open ? "/api/v1/admin/suppliers?page_size=100&status=active" : null);
  const adapters = useApi<AdapterInfo[]>(open ? "/api/v1/admin/adapters" : null);
  const [clientId, setClientId] = useState(fixedClientId ? String(fixedClientId) : "");
  const [supplierId, setSupplierId] = useState("");
  const [code, setCode] = useState("");
  const [name, setName] = useState("");
  const [environment, setEnvironment] = useState<Environment>("sandbox");
  const [baseUrl, setBaseUrl] = useState("");
  const [nationality, setNationality] = useState("");
  const [settings, setSettings] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  // The chosen supplier's adapter settings, e.g. TravelgateX's access: required ones must
  // be set before the connection exists.
  const slug = suppliers.data?.items.find((s) => String(s.id) === supplierId)?.slug;
  const authSettings = adapters.data?.find((a) => a.slug === slug)?.auth_settings ?? [];

  function chooseSupplier(id: string) {
    setSupplierId(id);
    setSettings({});
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const profile = await apiFetch<Profile>("/api/v1/admin/profiles", {
        json: {
          client_id: Number(clientId),
          supplier_id: Number(supplierId),
          profile_code: code,
          profile_name: name,
          environment,
          base_url: baseUrl || null,
          nationality: nationality || null,
          ...(authSettings.length ? { auth_config: settingValues(authSettings, settings) } : {}),
        },
      });
      router.push(`/connections/${profile.id}`);
    } catch (err) {
      setError(errorMessage(err));
      setBusy(false);
    }
  }

  return (
    <Modal open={open} title="New connection" onClose={onClose} wide>
      <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
        <Field label="Client" htmlFor="conn_client">
          <Select id="conn_client" required value={clientId} disabled={Boolean(fixedClientId)} onChange={(e) => setClientId(e.target.value)}>
            <option value="">Select client…</option>
            {clients.data?.items.map((c) => (
              <option key={c.id} value={c.id}>
                {c.client_code} — {c.client_name}
              </option>
            ))}
          </Select>
        </Field>
        <Field label="Supplier" htmlFor="conn_supplier">
          <Select id="conn_supplier" required value={supplierId} onChange={(e) => chooseSupplier(e.target.value)}>
            <option value="">Select supplier…</option>
            {suppliers.data?.items.map((s) => (
              <option key={s.id} value={s.id}>
                {s.supplier_code} — {s.supplier_name}
              </option>
            ))}
          </Select>
        </Field>
        <Field label="Profile code" htmlFor="conn_code" hint="Unique within the client, e.g. XCLIENT-TBO-PROD.">
          <TextInput id="conn_code" required value={code} onChange={(e) => setCode(e.target.value)} />
        </Field>
        <Field label="Profile name" htmlFor="conn_name">
          <TextInput id="conn_name" required value={name} onChange={(e) => setName(e.target.value)} />
        </Field>
        <Field label="Environment" htmlFor="conn_env" hint="Cannot be changed later. Tokens only reach profiles of their own environment.">
          <Select id="conn_env" value={environment} onChange={(e) => setEnvironment(e.target.value as Environment)}>
            <option value="sandbox">Sandbox</option>
            <option value="production">Production</option>
          </Select>
        </Field>
        <Field label="Base URL" htmlFor="conn_base" hint="Must use one of the supplier's allowed hosts.">
          <TextInput id="conn_base" value={baseUrl} onChange={(e) => setBaseUrl(e.target.value)} placeholder="https://api.supplier.com" />
        </Field>
        <NationalityField id="conn_nationality" value={nationality} onChange={setNationality} />
        {authSettings.length ? (
          <div className="grid gap-4 rounded-md border border-line p-3 sm:col-span-2 sm:grid-cols-2">
            <p className="text-xs text-ink-subtle sm:col-span-2">
              Supplier authentication settings. Fields marked * are required. You can change them later in the connection&apos;s Supplier authentication.
            </p>
            {authSettings.map((s) => (
              <AuthSettingField
                key={s.key}
                setting={s}
                idPrefix="conn_auth"
                value={settings[s.key] ?? ""}
                onChange={(v) => setSettings((prev) => ({ ...prev, [s.key]: v }))}
              />
            ))}
          </div>
        ) : null}
        <p className="self-end text-xs text-ink-subtle">New connections start with a 90 s timeout and no retries; change them in Settings.</p>
        <div className="flex flex-col gap-3 sm:col-span-2">
          <ErrorBanner message={error} />
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={onClose}>
              Cancel
            </Button>
            <Button type="submit" disabled={busy || !clientId || !supplierId || !code || !name || !nationalityOk(nationality) || !settingsOk(authSettings, settings)}>
              {busy ? "Creating…" : "Create connection"}
            </Button>
          </div>
        </div>
      </form>
    </Modal>
  );
}
