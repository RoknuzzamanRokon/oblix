/** Shapes of the client (machine) API, as a client token sees it. */

export type ClientMe = {
  client_code: string;
  client_name: string;
  environment: string;
  token: {
    name: string;
    display_prefix: string;
    environment: string;
    scopes: string[];
    expires_at: string | null;
  };
};

export type ClientConnection = {
  supplier: string;
  supplier_name: string;
  profile_code: string;
  profile_name: string;
  environment: string;
  is_default: boolean;
  selected: boolean;
  operations: string[];
  /** Guest nationality / residency to search with, null when not set. */
  nationality: string | null;
};

export type ClientConnectionList = {
  client_code: string;
  environment: string;
  connections: ClientConnection[];
};

export type OperationResponse = {
  success: true;
  supplier: string;
  operation: string;
  environment: string;
  profile_code: string;
  data: unknown;
  meta: {
    request_id: string | null;
    latency_ms: number;
    attempts: number;
    supplier_status: number | null;
    idempotent_replay: boolean;
  };
};
