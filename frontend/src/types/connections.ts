export type Environment = "sandbox" | "production";
export type ProfileStatus = "active" | "testing" | "disabled";

export type Profile = {
  id: number;
  client_id: number;
  client_code: string;
  client_name: string;
  supplier_id: number;
  supplier_code: string;
  supplier_name: string;
  supplier_slug: string;
  profile_code: string;
  profile_name: string;
  environment: Environment;
  status: ProfileStatus;
  priority: number;
  is_default: boolean;
  base_url: string | null;
  timeout_seconds: number;
  retry_limit: number;
  /** Guest nationality / residency (ISO 3166-1 alpha-2), null when not set. */
  nationality: string | null;
  created_at: string;
  updated_at: string;
};

export type ProfileListItem = Profile & {
  readiness: { ready: boolean; label: string; issues: number };
  last_test: { status: "success" | "failed"; error_code: string | null; latency_ms: number | null; tested_at: string } | null;
};

export type CredentialStatus = {
  credential_key: string;
  credential_type: string;
  is_set: boolean;
  masked_value: string;
  encryption_key_version: string;
  expires_at: string | null;
  last_rotated_at: string | null;
  updated_at: string;
};

export type CredentialList = {
  profile_id: number;
  credentials: CredentialStatus[];
  required_keys: string[];
  missing_keys: string[];
};

export type EffectiveEndpoint = {
  endpoint_key: string;
  url: string;
  http_method: string;
  content_type: string;
  source: "adapter" | "override";
  extra_config: Record<string, unknown>;
};

export type EndpointOverride = {
  endpoint_key: string;
  base_url: string | null;
  path: string | null;
  http_method: string | null;
  content_type: string | null;
  extra_config: Record<string, unknown> | null;
};

export type EndpointsView = {
  profile_id: number;
  base_url: string | null;
  endpoints: EffectiveEndpoint[];
  overrides: EndpointOverride[];
  error: string | null;
};

/** A non-secret connection setting the adapter reads, e.g. TravelgateX's access code. */
export type AuthSetting = {
  key: string;
  label: string;
  description: string;
  /** Required: no default, every connection sets its own; asked when it is created. */
  required: boolean;
  /** Full-match regex for the value. */
  pattern: string | null;
  /** What the adapter uses when an optional setting is empty. */
  default: string | null;
  /** When not empty, the only values allowed, each with a short description: shown as a list. */
  choices: SettingChoice[];
};

export type SettingChoice = { value: string; description: string };

export type AuthView = {
  profile_id: number;
  auth_type: string;
  auth_config: Record<string, string | number | boolean>;
  token_endpoint: string | null;
  configured: boolean;
  allowed_auth_types: string[];
  allowed_config_keys: string[];
  required_credentials: string[];
  settings: AuthSetting[];
};

export type Readiness = {
  profile_id: number;
  ready: boolean;
  adapter_available: boolean;
  auth_type: string | null;
  base_url: string | null;
  required_credentials: string[];
  missing_credentials: string[];
  supported_operations: string[];
  problems: string[];
};

export type ConnectionTest = {
  id: number;
  profile_id: number;
  tested_by: number | null;
  status: "success" | "failed";
  latency_ms: number | null;
  error_code: string | null;
  safe_message: string | null;
  tested_at: string;
};

export const CREDENTIAL_TYPES = [
  "username",
  "password",
  "api_key",
  "client_id",
  "client_secret",
  "token",
  "certificate",
  "secret",
  "other",
] as const;
