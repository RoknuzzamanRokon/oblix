"use client";

import { Pencil } from "lucide-react";
import { useState, type FormEvent } from "react";

import { Card } from "@/components/Card";
import { Button } from "@/components/ui/Button";
import { ErrorBanner, Loading, SuccessBanner } from "@/components/ui/Feedback";
import { Field, TextInput } from "@/components/ui/Field";
import { Segmented } from "@/components/ui/Segmented";
import { useAuth } from "@/features/auth/AuthProvider";
import { AuthSettingField, settingsOk } from "@/features/connections/AuthSettingsFields";
import { apiFetch, errorMessage } from "@/lib/api";
import { useApi } from "@/lib/hooks/useApi";
import type { AuthView } from "@/types/connections";

const AUTH_LABELS: Record<string, string> = {
  none: "None",
  basic: "Basic",
  api_key: "API key",
  bearer: "Bearer",
  oauth2_client_credentials: "OAuth2",
  custom: "Custom",
};

const KEYS_BY_TYPE: Record<string, string[]> = {
  api_key: ["header_name", "query_param", "value_prefix"],
  oauth2_client_credentials: ["scope", "audience"],
};

export function AuthCard({ profileId, version, onChanged }: { profileId: number; version: number; onChanged: () => void }) {
  const { data, error } = useApi<AuthView>(`/api/v1/admin/profiles/${profileId}/auth?v=${version}`);
  return (
    <Card title="Supplier authentication" meta={data && !data.configured ? "Adapter default" : undefined}>
      <ErrorBanner message={error} />
      {!data ? (error ? null : <Loading />) : <AuthForm key={`${data.auth_type}-${version}`} view={data} onChanged={onChanged} />}
    </Card>
  );
}

function savedConfig(view: AuthView): Record<string, string> {
  return Object.fromEntries(Object.entries(view.auth_config).map(([k, v]) => [k, String(v)]));
}

/** Read-only until "Edit"; then Cancel and "Save authentication" (enabled once something changed). */
function AuthForm({ view, onChanged }: { view: AuthView; onChanged: () => void }) {
  const { can } = useAuth();
  const editable = can("profiles.write");
  const [editing, setEditing] = useState(false);
  const [draftType, setDraftType] = useState(view.auth_type);
  const [draftConfig, setDraftConfig] = useState<Record<string, string>>(savedConfig(view));
  const [draftEndpoint, setDraftEndpoint] = useState(view.token_endpoint ?? "");
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  // Outside edit mode the form shows what is saved.
  const authType = editing ? draftType : view.auth_type;
  const config = editing ? draftConfig : savedConfig(view);
  const tokenEndpoint = editing ? draftEndpoint : (view.token_endpoint ?? "");

  const adapterKeys = view.allowed_config_keys.filter((k) => !Object.values(KEYS_BY_TYPE).flat().includes(k));
  const keys = [...(KEYS_BY_TYPE[authType] ?? []), ...adapterKeys];
  // Described settings (label, required, format), e.g. TravelgateX's access and client.
  const settingByKey = new Map(view.settings.map((st) => [st.key, st]));
  const missingRequired = view.settings.filter((st) => st.required && !(config[st.key] ?? "").trim()).map((st) => st.label);

  const initial = savedConfig(view);
  const dirty =
    editing &&
    (draftType !== view.auth_type ||
      (draftType === "oauth2_client_credentials" && draftEndpoint.trim() !== (view.token_endpoint ?? "")) ||
      keys.some((k) => (draftConfig[k] ?? "").trim() !== (initial[k] ?? "").trim()));

  function startEditing() {
    // Start from the saved values, not from an earlier abandoned edit.
    setDraftType(view.auth_type);
    setDraftConfig(savedConfig(view));
    setDraftEndpoint(view.token_endpoint ?? "");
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
    setSaved(null);
    try {
      const authConfig = Object.fromEntries(Object.entries(config).filter(([k, v]) => keys.includes(k) && v.trim() !== ""));
      await apiFetch(`/api/v1/admin/profiles/${view.profile_id}/auth`, {
        method: "PUT",
        json: {
          auth_type: authType,
          auth_config: authConfig,
          token_endpoint: authType === "oauth2_client_credentials" ? tokenEndpoint || null : null,
        },
      });
      setEditing(false);
      setSaved("Authentication settings saved.");
      onChanged();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-4">
      <div className="flex flex-col gap-1.5">
        <span className="text-xs font-medium text-ink-soft">Auth type</span>
        <div className="overflow-x-auto">
          <Segmented
            label="Auth type"
            disabled={!editing}
            value={authType}
            onChange={setDraftType}
            options={view.allowed_auth_types.map((t) => ({ value: t, label: AUTH_LABELS[t] ?? t }))}
          />
        </div>
      </div>
      {authType === "oauth2_client_credentials" || keys.length > 0 ? (
        <div className="grid gap-4 sm:grid-cols-2">
          {authType === "oauth2_client_credentials" ? (
            <div className="sm:col-span-2">
              <Field label="Token endpoint" htmlFor="auth_token_endpoint" hint="Must use an allowed supplier host.">
                <TextInput
                  id="auth_token_endpoint"
                  className="font-mono"
                  value={tokenEndpoint}
                  disabled={!editing}
                  onChange={(e) => setDraftEndpoint(e.target.value)}
                  placeholder="https://auth.supplier.com/oauth/token"
                />
              </Field>
            </div>
          ) : null}
          {keys.map((k) => {
            const setting = settingByKey.get(k);
            const onChange = (value: string) => setDraftConfig((prev) => ({ ...prev, [k]: value }));
            return setting ? (
              <AuthSettingField key={k} setting={setting} idPrefix="auth_cfg" value={config[k] ?? ""} disabled={!editing} onChange={onChange} />
            ) : (
              <Field key={k} label={k} htmlFor={`auth_cfg_${k}`}>
                <TextInput id={`auth_cfg_${k}`} className="font-mono" value={config[k] ?? ""} disabled={!editing} onChange={(e) => onChange(e.target.value)} />
              </Field>
            );
          })}
        </div>
      ) : null}
      <p className="text-xs text-ink-subtle">
        Required credentials for this auth type: <span className="font-mono">{view.required_credentials.join(", ") || "none"}</span>.
        Secrets go in Credentials, never here.
      </p>
      {!editing && missingRequired.length ? (
        <p className="text-xs text-err-text">Not set: {missingRequired.join(", ")}. The connection cannot be used until they are saved.</p>
      ) : null}
      <ErrorBanner message={error} />
      <SuccessBanner message={saved} />
      {editable ? (
        <div className="flex justify-end gap-2">
          {editing ? (
            <>
              <Button onClick={cancel} disabled={busy}>
                Cancel
              </Button>
              <Button type="submit" variant="primary" disabled={busy || !dirty || !settingsOk(view.settings, draftConfig)}>
                {busy ? "Saving…" : "Save authentication"}
              </Button>
            </>
          ) : (
            <Button icon={Pencil} onClick={startEditing}>
              Edit
            </Button>
          )}
        </div>
      ) : null}
    </form>
  );
}
