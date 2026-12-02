"use client";

import { Pencil } from "lucide-react";
import { useState, type FormEvent } from "react";

import { Card } from "@/components/Card";
import { Button } from "@/components/ui/Button";
import { ErrorBanner, SuccessBanner } from "@/components/ui/Feedback";
import { Field, Select, TextInput } from "@/components/ui/Field";
import { useAuth } from "@/features/auth/AuthProvider";
import { NationalityField, nationalityOk } from "@/features/connections/NationalityField";
import { apiFetch, errorMessage } from "@/lib/api";
import type { Profile, ProfileStatus } from "@/types/connections";

type Form = { name: string; status: ProfileStatus; baseUrl: string; priority: string; timeout: string; retries: string; nationality: string };

function formOf(profile: Profile): Form {
  return {
    name: profile.profile_name,
    status: profile.status,
    baseUrl: profile.base_url ?? "",
    priority: String(profile.priority),
    timeout: String(profile.timeout_seconds),
    retries: String(profile.retry_limit),
    nationality: profile.nationality ?? "",
  };
}

/** Read-only until "Edit"; then Cancel and "Save settings" (enabled once something changed). */
export function SettingsCard({ profile, onSaved }: { profile: Profile; onSaved: (p: Profile) => void }) {
  const { can } = useAuth();
  const editable = can("profiles.write");
  const current = formOf(profile);
  const [editing, setEditing] = useState(false);
  const [form, setForm] = useState<Form>(current);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const shown = editing ? form : current;
  const dirty = editing && (Object.keys(current) as (keyof Form)[]).some((key) => form[key] !== current[key]);

  function set<K extends keyof Form>(key: K, value: Form[K]) {
    setForm((f) => ({ ...f, [key]: value }));
  }

  function startEditing() {
    // Start from the saved values, not from an earlier abandoned edit.
    setForm(formOf(profile));
    setError(null);
    setNotice(null);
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
    try {
      onSaved(
        await apiFetch<Profile>(`/api/v1/admin/profiles/${profile.id}`, {
          method: "PATCH",
          json: {
            profile_name: form.name,
            status: form.status,
            base_url: form.baseUrl,
            priority: Number(form.priority),
            timeout_seconds: Number(form.timeout),
            retry_limit: Number(form.retries),
            nationality: form.nationality,
          },
        }),
      );
      setEditing(false);
      setNotice("Settings saved.");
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
          <TextInput id="p_name" value={shown.name} disabled={!editing} onChange={(e) => set("name", e.target.value)} required />
        </Field>
        <Field label="Status" htmlFor="p_status" hint="Testing: only admin connection tests can use it.">
          <Select id="p_status" value={shown.status} disabled={!editing} onChange={(e) => set("status", e.target.value as ProfileStatus)}>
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
              value={shown.baseUrl}
              disabled={!editing}
              onChange={(e) => set("baseUrl", e.target.value)}
              placeholder="https://api.supplier.com"
            />
          </Field>
        </div>
        <Field label="Priority" htmlFor="p_priority" hint="Lower wins when there is no usable default.">
          <TextInput id="p_priority" type="number" min={0} max={10000} value={shown.priority} disabled={!editing} onChange={(e) => set("priority", e.target.value)} />
        </Field>
        <div className="grid grid-cols-2 gap-4">
          <Field label="Timeout (s)" htmlFor="p_timeout">
            <TextInput id="p_timeout" type="number" min={1} max={300} value={shown.timeout} disabled={!editing} onChange={(e) => set("timeout", e.target.value)} />
          </Field>
          <Field label="Retries" htmlFor="p_retries" hint="Read operations only.">
            <TextInput id="p_retries" type="number" min={0} max={5} value={shown.retries} disabled={!editing} onChange={(e) => set("retries", e.target.value)} />
          </Field>
        </div>
        <NationalityField id="p_nationality" value={shown.nationality} disabled={!editing} onChange={(value) => set("nationality", value)} />
        <div className="flex flex-col gap-2 empty:hidden sm:col-span-2">
          <ErrorBanner message={error} />
          <SuccessBanner message={notice} />
        </div>
        {editable ? (
          <div className="flex flex-wrap items-center justify-between gap-2 border-t border-line-soft pt-4 sm:col-span-2">
            <Button disabled={profile.is_default || profile.status === "disabled"} onClick={() => void makeDefault()}>
              {profile.is_default ? "Default connection" : "Set as default"}
            </Button>
            <div className="flex items-center gap-2">
              {editing ? (
                <>
                  <Button onClick={cancel} disabled={busy}>
                    Cancel
                  </Button>
                  <Button type="submit" variant="primary" disabled={busy || !dirty || !form.name.trim() || !nationalityOk(form.nationality)}>
                    {busy ? "Saving…" : "Save settings"}
                  </Button>
                </>
              ) : (
                <Button icon={Pencil} onClick={startEditing}>
                  Edit
                </Button>
              )}
            </div>
          </div>
        ) : null}
      </form>
    </Card>
  );
}
