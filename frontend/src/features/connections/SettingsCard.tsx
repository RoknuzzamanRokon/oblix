"use client";

import { useState, type FormEvent } from "react";

import { Card } from "@/components/Card";
import { Button } from "@/components/ui/Button";
import { ErrorBanner, SuccessBanner } from "@/components/ui/Feedback";
import { Field, Select, TextInput } from "@/components/ui/Field";
import { useAuth } from "@/features/auth/AuthProvider";
import { apiFetch, errorMessage } from "@/lib/api";
import type { Profile, ProfileStatus } from "@/types/connections";

export function SettingsCard({ profile, onSaved }: { profile: Profile; onSaved: (p: Profile) => void }) {
  const { can } = useAuth();
  const editable = can("profiles.write");
  const [name, setName] = useState(profile.profile_name);
  const [status, setStatus] = useState<ProfileStatus>(profile.status);
  const [baseUrl, setBaseUrl] = useState(profile.base_url ?? "");
  const [priority, setPriority] = useState(String(profile.priority));
  const [timeout, setTimeoutValue] = useState(String(profile.timeout_seconds));
  const [retries, setRetries] = useState(String(profile.retry_limit));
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
        await apiFetch<Profile>(`/api/v1/admin/profiles/${profile.id}`, {
          method: "PATCH",
          json: {
            profile_name: name,
            status,
            base_url: baseUrl,
            priority: Number(priority),
            timeout_seconds: Number(timeout),
            retry_limit: Number(retries),
          },
        }),
      );
      setSaved("Settings saved.");
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  async function makeDefault() {
    setError(null);
    try {
      onSaved(await apiFetch<Profile>(`/api/v1/admin/profiles/${profile.id}/set-default`, { method: "POST" }));
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  return (
    <Card title="Settings" meta={profile.profile_code}>
      <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
        <Field label="Name" htmlFor="p_name">
          <TextInput id="p_name" value={name} disabled={!editable} onChange={(e) => setName(e.target.value)} required />
        </Field>
        <Field label="Status" htmlFor="p_status" hint="Testing: only admin connection tests can use it.">
          <Select id="p_status" value={status} disabled={!editable} onChange={(e) => setStatus(e.target.value as ProfileStatus)}>
            <option value="active">Active</option>
            <option value="testing">Testing</option>
            <option value="disabled">Disabled</option>
          </Select>
        </Field>
        <div className="sm:col-span-2">
          <Field label="Base URL" htmlFor="p_base" hint="Must match one of the supplier's allowed hosts. Leave empty to use the adapter default.">
            <TextInput
              id="p_base"
              className="font-mono"
              value={baseUrl}
              disabled={!editable}
              onChange={(e) => setBaseUrl(e.target.value)}
              placeholder="https://api.supplier.com"
            />
          </Field>
        </div>
        <Field label="Priority" htmlFor="p_priority" hint="Lower wins when there is no usable default.">
          <TextInput id="p_priority" type="number" min={0} max={10000} value={priority} disabled={!editable} onChange={(e) => setPriority(e.target.value)} />
        </Field>
        <div className="grid grid-cols-2 gap-4">
          <Field label="Timeout (s)" htmlFor="p_timeout">
            <TextInput id="p_timeout" type="number" min={1} max={300} value={timeout} disabled={!editable} onChange={(e) => setTimeoutValue(e.target.value)} />
          </Field>
          <Field label="Retries" htmlFor="p_retries" hint="Read operations only.">
            <TextInput id="p_retries" type="number" min={0} max={5} value={retries} disabled={!editable} onChange={(e) => setRetries(e.target.value)} />
          </Field>
        </div>
        <div className="flex flex-col gap-2 empty:hidden sm:col-span-2">
          <ErrorBanner message={error} />
          <SuccessBanner message={saved} />
        </div>
        {editable ? (
          <div className="flex flex-wrap items-center justify-between gap-2 border-t border-line-soft pt-4 sm:col-span-2">
            <Button disabled={profile.is_default || profile.status === "disabled"} onClick={() => void makeDefault()}>
              {profile.is_default ? "Default connection" : "Set as default"}
            </Button>
            <Button type="submit" variant="primary" disabled={busy || !name.trim()}>
              {busy ? "Saving…" : "Save settings"}
            </Button>
          </div>
        ) : null}
      </form>
    </Card>
  );
}
