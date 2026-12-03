import type { AuthSetting } from "@/types/connections";

export type ClientStatus = "active" | "suspended" | "disabled";
export type SupplierStatus = "active" | "disabled";

export type Client = {
  id: number;
  client_code: string;
  client_name: string;
  description: string | null;
  status: ClientStatus;
  created_at: string;
  updated_at: string;
};

export type ClientListItem = Client & {
  usage: {
    connection_count: number;
    production_connection_count: number;
    active_token_count: number;
    last_used_at: string | null;
  };
};

export type Capability = { capability_code: string; is_supported: boolean; notes: string | null };
export type AllowedHost = { host: string; note: string | null };

export type Supplier = {
  id: number;
  supplier_code: string;
  supplier_name: string;
  slug: string;
  description: string | null;
  status: SupplierStatus;
  created_at: string;
  updated_at: string;
};

export type SupplierListItem = Supplier & {
  adapter_installed: boolean;
  adapter_name: string | null;
  supported_operations: string[];
  host_count: number;
  connection_count: number;
  client_count: number;
};

export type AdapterInfo = {
  slug: string;
  display_name: string;
  auth_types: string[];
  default_auth_type: string;
  credentials: { key: string; credential_type: string; description: string }[];
  required_credentials_by_auth: Record<string, string[]>;
  operations: { operation: string; default_path: string; http_method: string; content_type: string; default_base_url: string | null }[];
  auth_config_keys: string[];
  auth_settings: AuthSetting[];
  notes: string;
};

export type SupplierDetail = Supplier & { capabilities: Capability[]; allowed_hosts: AllowedHost[] };

export const SUPPLIER_OPERATIONS = ["search", "availability", "booking", "cancel", "content"] as const;
