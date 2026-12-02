"use client";

import { Play, Power } from "lucide-react";
import { useCallback, useState } from "react";

import { PageHeader } from "@/components/PageHeader";
import { Badge, EnvBadge, Status } from "@/components/StatusPill";
import { Columns, PageFrame } from "@/components/shell/PageFrame";
import { Button } from "@/components/ui/Button";
import { ErrorBanner, Loading } from "@/components/ui/Feedback";
import { ActivityFeed } from "@/features/ActivityFeed";
import { useAuth } from "@/features/auth/AuthProvider";
import { RequirePermission } from "@/features/auth/RequirePermission";
import { AuthCard } from "@/features/connections/AuthCard";
import { CredentialsCard } from "@/features/connections/CredentialsCard";
import { EndpointsCard } from "@/features/connections/EndpointsCard";
import { ReadinessCard } from "@/features/connections/ReadinessCard";
import { ResolutionPath } from "@/features/connections/ResolutionPath";
import { SettingsCard } from "@/features/connections/SettingsCard";
import { TestsCard } from "@/features/connections/TestsCard";
import { apiFetch, errorMessage } from "@/lib/api";
import { formatRelative } from "@/lib/format";
import { useApi } from "@/lib/hooks/useApi";
import type { ConnectionTest, Profile } from "@/types/connections";

export function ConnectionDetail({ id }: { id: string }) {
  const { can } = useAuth();
  const { data: profile, error, loading, setData } = useApi<Profile>(`/api/v1/admin/profiles/${encodeURIComponent(id)}`);
  const [version, setVersion] = useState(0);
  const [testing, setTesting] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const bump = useCallback(() => setVersion((v) => v + 1), []);

  if (loading && !profile) {
    return (
      <PageFrame crumbs={[{ label: "Connections", href: "/connections" }, { label: "…" }]}>
        <Loading rows={8} />
      </PageFrame>
    );
  }
  if (error || !profile) {
    return (
      <PageFrame crumbs={[{ label: "Connections", href: "/connections" }, { label: "Not found" }]}>
        <ErrorBanner message={error ?? "Connection not found."} />
      </PageFrame>
    );
  }

  const saved = (p: Profile) => {
    setData(p);
    bump();
  };

  async function runTest() {
    if (!profile) return;
    setTesting(true);
    setActionError(null);
    try {
      await apiFetch<ConnectionTest>(`/api/v1/admin/profiles/${profile.id}/test`, { method: "POST" });
      bump();
    } catch (err) {
      setActionError(errorMessage(err));
    } finally {
      setTesting(false);
    }
  }

  async function toggleEnabled() {
    if (!profile) return;
    const next = profile.status === "disabled" ? "active" : "disabled";
    if (next === "disabled" && !window.confirm(`Disable ${profile.profile_code}? Client calls through it stop immediately.`)) return;
    setActionError(null);
    try {
      saved(await apiFetch<Profile>(`/api/v1/admin/profiles/${profile.id}`, { method: "PATCH", json: { status: next } }));
    } catch (err) {
      setActionError(errorMessage(err));
    }
  }

  return (
    <PageFrame
      crumbs={[
        { label: "Connections", href: "/connections" },
        { label: profile.client_code, href: `/clients/${profile.client_id}`, mono: true },
        { label: profile.profile_code, mono: true },
      ]}
      actions={
        <>
          {can("profiles.write") ? (
            <Button icon={Power} onClick={() => void toggleEnabled()}>
              {profile.status === "disabled" ? "Enable" : "Disable"}
            </Button>
          ) : null}
          {can("connections.test") ? (
            <Button variant="primary" icon={Play} disabled={testing} onClick={() => void runTest()}>
              {testing ? "Testing…" : "Run connection test"}
            </Button>
          ) : null}
        </>
      }
    >
      <PageHeader
        title={
          <>
            {profile.client_code} <span className="font-normal text-ink-faint">→</span> {profile.supplier_name}
          </>
        }
        meta={
          <>
            <Status value={profile.status} />
            <EnvBadge env={profile.environment} />
            {profile.is_default ? <Badge>Default for {profile.client_code} · {profile.supplier_code}</Badge> : null}
            {profile.nationality ? <Badge>Nationality {profile.nationality}</Badge> : <Badge tone="quiet">Nationality not set</Badge>}
            <span>Updated {formatRelative(profile.updated_at)}</span>
          </>
        }
      />
      <ErrorBanner message={actionError} />
      <ResolutionPath profile={profile} version={version} />
      <Columns
        main={
          <>
            <CredentialsCard profileId={profile.id} version={version} onChanged={bump} />
            <EndpointsCard profileId={profile.id} version={version} onChanged={bump} />
            <AuthCard profileId={profile.id} version={version} onChanged={bump} />
            <SettingsCard key={profile.updated_at} profile={profile} onSaved={saved} />
          </>
        }
        side={
          <>
            <ReadinessCard profileId={profile.id} supplierSlug={profile.supplier_slug} version={version} />
            <TestsCard profileId={profile.id} version={version} />
            <RequirePermission permission="audit.read">
              <ActivityFeed title="Activity" resourceType="profile" resourceId={profile.id} />
            </RequirePermission>
          </>
        }
      />
    </PageFrame>
  );
}
