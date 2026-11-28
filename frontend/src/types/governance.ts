export type Token = {
  id: number;
  client_id: number;
  client_code: string;
  token_name: string;
  token_prefix: string;
  display_prefix: string;
  environment: "sandbox" | "production";
  scopes: string[];
  status: "active" | "expired" | "revoked";
  expires_at: string | null;
  last_used_at: string | null;
  revoked_at: string | null;
  rotated_from_id: number | null;
  created_at: string;
};

export type TokenCreated = { token: Token; raw_token: string };

export const CLIENT_SCOPES = [
  { value: "connections:read", label: "List connections" },
  { value: "ops:availability", label: "Availability" },
  { value: "ops:search", label: "Search" },
  { value: "ops:content", label: "Content" },
  { value: "ops:booking", label: "Booking" },
  { value: "ops:cancel", label: "Cancel" },
] as const;

export type AuditLog = {
  id: number;
  actor_type: string;
  actor_admin_id: number | null;
  actor_label: string | null;
  client_id: number | null;
  action: string;
  resource_type: string | null;
  resource_id: string | null;
  ip_address: string | null;
  request_id: string | null;
  safe_metadata: Record<string, unknown> | null;
  created_at: string;
};

export type AdminSummary = {
  id: number;
  email: string;
  full_name: string;
  status: string;
  roles: string[];
  last_login_at: string | null;
  created_at: string;
};

export type RoleInfo = { name: string; description: string | null; permissions: string[] };

export type AttentionItem = {
  severity: "error" | "warn";
  title: string;
  detail: string;
  resource_type: "profile" | "tokens" | "supplier";
  resource_id: number | null;
};

export type HealthRow = {
  profile_id: number;
  profile_code: string;
  client_code: string;
  supplier_slug: string;
  supplier_name: string;
  environment: "sandbox" | "production";
  status: "success" | "failed";
  error_code: string | null;
  latency_ms: number | null;
  tested_at: string;
};

export type DashboardSummary = {
  clients: { total: number; by_status: Record<string, number> };
  suppliers: { total: number; by_status: Record<string, number> };
  connections: { total: number; by_status: Record<string, number> };
  connections_by_environment: Record<string, number>;
  active_tokens: number;
  tokens_expiring_30d: number;
  failed_tests_24h: { profile_id: number; profile_code: string; client_code: string; error_code: string | null; tested_at: string }[];
  adapters_installed: number;
  attention: AttentionItem[];
  health: HealthRow[];
  system: {
    environment: string;
    version: string;
    database: string;
    schema_revision: string | null;
    active_key_version: string | null;
  };
};
