export type TrafficEvent = {
  id: number;
  client_id: number;
  created_at: string;
  method: string;
  endpoint: string;
  environment: "sandbox" | "production";
  supplier_slug: string | null;
  operation: string;
  profile_id: number | null;
  token_id: number | null;
  status: "success" | "failed";
  http_status: number;
  error_code: string | null;
  supplier_status: number | null;
  latency_ms: number;
  attempts: number;
  request_id: string | null;
  token_name: string | null;
  token_prefix: string | null;
  blocked_at_oblix: boolean;
};

/** One OBLIX route (method + path), across environments. */
export type TrafficEndpoint = {
  method: string;
  endpoint: string;
  supplier_slug: string | null;
  operation: string;
  count: number;
  failed: number;
  last_minute: number;
  avg_ms: number;
  p50_ms: number | null;
  p95_ms: number | null;
  last_status: "success" | "failed";
  last_http_status: number;
  last_error_code: string | null;
  last_at: string;
};

export type TrafficApp = {
  client_id: number;
  token_id: number | null;
  token_name: string;
  token_prefix: string | null;
  environment: string;
  count: number;
  failed: number;
  last_at: string;
};

export type TrafficClient = {
  client_id: number;
  client_code: string;
  client_name: string;
  count: number;
  failed: number;
  last_minute: number;
  p95_ms: number | null;
  last_at: string;
  per_minute: number[];
};

export type TrafficSupplier = {
  supplier_slug: string;
  count: number;
  failed: number;
  last_minute: number;
  p95_ms: number | null;
};

export type TrafficCell = {
  client_id: number;
  supplier_slug: string;
  count: number;
  failed: number;
  p95_ms: number | null;
};

export type TrafficProblem = {
  client_id: number;
  error_code: string;
  operation: string;
  supplier_slug: string | null;
  blocked_at_oblix: boolean;
  count: number;
  last_at: string;
};

export type TrafficResponse = {
  client_id: number | null;
  environment: string | null;
  window_minutes: number;
  generated_at: string;
  latest_id: number | null;
  events: TrafficEvent[];
  summary: {
    total: number;
    failed: number;
    blocked: number;
    success_rate: number | null;
    p50_ms: number | null;
    p95_ms: number | null;
    per_minute: number[];
    failed_per_minute: number[];
    truncated: boolean;
  };
  clients: TrafficClient[];
  endpoints: TrafficEndpoint[];
  suppliers: TrafficSupplier[];
  cells: TrafficCell[];
  apps: TrafficApp[];
  problems: TrafficProblem[];
};
