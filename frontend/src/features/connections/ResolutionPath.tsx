"use client";

import { cn } from "@/components/ui/cn";
import { useAuth } from "@/features/auth/AuthProvider";
import { formatLatency, formatRelative } from "@/lib/format";
import { buildQuery, useApi } from "@/lib/hooks/useApi";
import type { Paginated } from "@/types/api";
import type { AuthView, ConnectionTest, Profile, ProfileListItem } from "@/types/connections";
import type { Token } from "@/types/governance";

function Step({ label, value, highlight = false }: { label: string; value: string; highlight?: boolean }) {
  return (
    <li
      className={cn(
        "flex min-w-0 flex-col gap-1 rounded-lg border px-3 py-2.5",
        highlight ? "border-accent bg-accent-wash" : "border-line-field bg-raised",
      )}
    >
      <span className={cn("text-[11px]", highlight ? "text-accent-text" : "text-ink-subtle")}>{label}</span>
      <span className={cn("truncate font-mono text-xs", highlight ? "text-ink" : "text-ink-muted")} title={value}>
        {value}
      </span>
    </li>
  );
}

function hostOf(url: string | null): string {
  if (!url) return "not set";
  try {
    return new URL(url).host;
  } catch {
    return url;
  }
}

/** How a client request reaches this profile: token → client/scope → profile → adapter → supplier. */
export function ResolutionPath({ profile, version }: { profile: Profile; version: number }) {
  const { can } = useAuth();
  const tokens = useApi<Paginated<Token>>(
    can("tokens.read") ? `/api/v1/admin/clients/${profile.client_id}/tokens${buildQuery({ active_only: "true", page_size: 50 })}` : null,
  );
  const auth = useApi<AuthView>(`/api/v1/admin/profiles/${profile.id}/auth?v=${version}`);
  const tests = useApi<Paginated<ConnectionTest>>(`/api/v1/admin/profiles/${profile.id}/tests?page_size=1&v=${version}`);
  const siblings = useApi<Paginated<ProfileListItem>>(`/api/v1/admin/profiles${buildQuery({ supplier_id: profile.supplier_id, page_size: 100 })}`);

  const token = tokens.data?.items.find((t) => t.environment === profile.environment);
  const scopes = token?.scopes.filter((s) => s.startsWith("ops:")) ?? [];
  const otherClients = new Set((siblings.data?.items ?? []).filter((p) => p.client_id !== profile.client_id).map((p) => p.client_code));
  const lastTest = tests.data?.items[0];

  return (
    <section aria-label="How a request resolves" className="flex flex-col gap-3.5 rounded-xl border border-line bg-surface px-5 py-[18px]">
      <div className="flex flex-wrap items-baseline justify-between gap-3">
        <h2 className="text-sm font-medium">Resolution path</h2>
        <span className="text-xs text-ink-subtle">
          {lastTest ? `Last tested ${formatRelative(lastTest.tested_at)} · ${formatLatency(lastTest.latency_ms)}` : "Not tested yet"}
        </span>
      </div>
      <ol className="grid grid-cols-[repeat(auto-fit,minmax(170px,1fr))] gap-2">
        <Step label="Client token" value={token ? `${token.display_prefix}…` : tokens.data ? "no active token" : "—"} />
        <Step label="Client · scope" value={`${profile.client_code}${scopes.length ? ` · ${scopes.join(", ")}` : ""}`} />
        <Step label="This profile" value={profile.profile_code} highlight />
        <Step label="Adapter · auth" value={`${profile.supplier_slug} · ${auth.data?.auth_type ?? "…"}`} />
        <Step label="Supplier host" value={hostOf(profile.base_url)} />
      </ol>
      <p className="text-xs text-ink-subtle">
        {otherClients.size > 0
          ? `${[...otherClients].slice(0, 3).join(", ")}${otherClients.size > 3 ? ` and ${otherClients.size - 3} more` : ""} use the same ${profile.supplier_slug} adapter with their own profiles and credentials. Nothing on this page is shared with them.`
          : `Only ${profile.client_code} connects to ${profile.supplier_name} so far. Other clients would get their own profile and credentials.`}
      </p>
    </section>
  );
}
