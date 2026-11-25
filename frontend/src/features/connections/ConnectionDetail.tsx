"use client";

import Link from "next/link";
import { useCallback, useState } from "react";

import { PageHeader } from "@/components/PageHeader";
import { Status } from "@/components/StatusPill";
import { ErrorBanner, Loading } from "@/components/ui/Feedback";
import { AuthCard } from "@/features/connections/AuthCard";
import { CredentialsCard } from "@/features/connections/CredentialsCard";
import { EndpointsCard } from "@/features/connections/EndpointsCard";
import { ProfileSettingsCard } from "@/features/connections/ProfileSettingsCard";
import { ReadinessCard } from "@/features/connections/ReadinessCard";
import { TestsCard } from "@/features/connections/TestsCard";
import { useApi } from "@/lib/hooks/useApi";
import type { Profile } from "@/types/connections";

export function ConnectionDetail({ id }: { id: string }) {
  const { data: profile, error, loading, setData } = useApi<Profile>(`/api/v1/admin/profiles/${encodeURIComponent(id)}`);
  const [version, setVersion] = useState(0);
  const bump = useCallback(() => setVersion((v) => v + 1), []);

  if (loading && !profile) return <Loading />;
  if (error || !profile) return <ErrorBanner message={error ?? "Connection not found."} />;

  const onProfileSaved = (p: Profile) => {
    setData(p);
    bump();
  };

  return (
    <>
      <PageHeader
        title={profile.profile_name}
        description={`${profile.client_code} → ${profile.supplier_name} · ${profile.environment}`}
        actions={
          <Link href="/connections" className="text-sm text-slate-500 hover:text-slate-800">
            ← All connections
          </Link>
        }
      />
      <div className="mb-6 flex flex-wrap items-center gap-3 text-sm">
        <span className="font-mono text-slate-700">{profile.profile_code}</span>
        <Status value={profile.status} />
        {profile.is_default ? (
          <span className="rounded bg-core-500/10 px-2 py-0.5 text-xs font-medium text-core-600">Default for this client &amp; supplier</span>
        ) : null}
        <span className={`rounded px-2 py-0.5 text-xs font-medium ${profile.environment === "production" ? "bg-rose-50 text-rose-700" : "bg-slate-100 text-slate-600"}`}>
          {profile.environment}
        </span>
        <Link href={`/clients/${profile.client_id}`} className="text-slate-500 underline-offset-2 hover:underline">
          Client {profile.client_code}
        </Link>
        <Link href={`/suppliers/${profile.supplier_id}`} className="text-slate-500 underline-offset-2 hover:underline">
          Supplier {profile.supplier_code}
        </Link>
      </div>

      <div className="grid gap-6 xl:grid-cols-3">
        <div className="space-y-6 xl:col-span-2">
          <ProfileSettingsCard key={profile.updated_at} profile={profile} onSaved={onProfileSaved} />
          <CredentialsCard profileId={profile.id} version={version} onChanged={bump} />
          <AuthCard profileId={profile.id} version={version} onChanged={bump} />
          <EndpointsCard profileId={profile.id} version={version} onChanged={bump} />
        </div>
        <div className="space-y-6">
          <ReadinessCard profileId={profile.id} version={version} />
          <TestsCard profileId={profile.id} />
        </div>
      </div>
    </>
  );
}
