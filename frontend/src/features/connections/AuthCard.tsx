"use client";

import { useState, type FormEvent } from "react";

import { Card } from "@/components/Card";
import { Button } from "@/components/ui/Button";
import { ErrorBanner, Loading, SuccessBanner } from "@/components/ui/Feedback";
import { Field, Select, TextInput } from "@/components/ui/Field";
import { useAuth } from "@/features/auth/AuthProvider";
import { apiFetch, errorMessage } from "@/lib/api";
import { useApi } from "@/lib/hooks/useApi";
import type { AuthView } from "@/types/connections";

const AUTH_LABELS: Record<string, string> = {
  none: "None",
  basic: "HTTP Basic (username + password)",
  api_key: "API key",
  bearer: "Static bearer token",
  oauth2_client_credentials: "OAuth2 client credentials",
  custom: "Adapter-specific",
};

const KEYS_BY_TYPE: Record<string, string[]> = {
  api_key: ["header_name", "query_param", "value_prefix"],
  oauth2_client_credentials: ["scope", "audience"],
};

export function AuthCard({ profileId, version, onChanged }: { profileId: number; version: number; onChanged: () => void }) {
  const { data, error } = useApi<AuthView>(`/api/v1/admin/profiles/${profileId}/auth?v=${version}`);
  return (
    <Card title="Supplier authentication">
      <ErrorBanner message={error} />
      {!data ? (error ? null : <Loading />) : <AuthForm key={`${data.auth_type}-${version}`} view={data} onChanged={onChanged} />}
    </Card>
  );
}

function AuthForm({ view, onChanged }: { view: AuthView; onChanged: () => void }) {
  const { can } = useAuth();
  const editable = can("profiles.write");
  const [authType, setAuthType] = useState(view.auth_type);
  const [config, setConfig] = useState<Record<string, string>>(
    Object.fromEntries(Object.entries(view.auth_config).map(([k, v]) => [k, String(v)])),
  );
  const [tokenEndpoint, setTokenEndpoint] = useState(view.token_endpoint ?? "");
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const adapterKeys = view.allowed_config_keys.filter((k) => !Object.values(KEYS_BY_TYPE).flat().includes(k));
  const keys = [...(KEYS_BY_TYPE[authType] ?? []), ...adapterKeys];

  async function submit(event: FormEvent) {
    event.preventDefault();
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
      setSaved("Authentication settings saved.");
      onChanged();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="space-y-4">
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Auth type" htmlFor="auth_type" hint={view.configured ? undefined : "Using the adapter default until saved."}>
          <Select id="auth_type" value={authType} disabled={!editable} onChange={(e) => setAuthType(e.target.value)}>
            {view.allowed_auth_types.map((t) => (
              <option key={t} value={t}>
                {AUTH_LABELS[t] ?? t}
              </option>
            ))}
          </Select>
        </Field>
        {authType === "oauth2_client_credentials" ? (
          <Field label="Token endpoint" htmlFor="auth_token_endpoint" hint="Must use an allowed supplier host.">
            <TextInput id="auth_token_endpoint" className="font-mono" value={tokenEndpoint} disabled={!editable} onChange={(e) => setTokenEndpoint(e.target.value)} placeholder="https://auth.supplier.com/oauth/token" />
          </Field>
        ) : null}
        {keys.map((k) => (
          <Field key={k} label={k} htmlFor={`auth_cfg_${k}`}>
            <TextInput id={`auth_cfg_${k}`} value={config[k] ?? ""} disabled={!editable} onChange={(e) => setConfig((prev) => ({ ...prev, [k]: e.target.value }))} />
          </Field>
        ))}
      </div>
      <p className="text-xs text-ink-subtle">
        Required credentials for this auth type: <span className="font-mono">{view.required_credentials.join(", ") || "none"}</span>.
        Secrets are never stored here — use the Credentials section.
      </p>
      <ErrorBanner message={error} />
      <SuccessBanner message={saved} />
      {editable ? (
        <div className="flex justify-end">
          <Button type="submit" disabled={busy}>
            {busy ? "Saving…" : "Save authentication"}
          </Button>
        </div>
      ) : null}
    </form>
  );
}
