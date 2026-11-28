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

export type SupplierDetail = Supplier & { capabilities: Capability[]; allowed_hosts: AllowedHost[] };

export const SUPPLIER_OPERATIONS = ["search", "availability", "booking", "cancel", "content"] as const;
