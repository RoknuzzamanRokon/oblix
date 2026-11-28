export type TrafficEvent = {
  id: number;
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

export type TrafficEndpoint = {
  method: string;
  endpoint: string;
  environment: string;
  supplier_slug: string | null;
  operation: string;
  count: number;
  failed: number;
  avg_ms: number;
  p95_ms: number | null;
  last_status: "success" | "failed";
  last_http_status: number;
  last_error_code: string | null;
  last_at: string;
};

export type TrafficApp = {
  token_id: number | null;
  token_name: string;
  token_prefix: string | null;
  environment: string;
  count: number;
  failed: number;
  last_at: string;
};

export type TrafficProblem = {
  error_code: string;
  operation: string;
  supplier_slug: string | null;
  blocked_at_oblix: boolean;
  count: number;
  last_at: string;
};

export type TrafficResponse = {
  client_id: number;
  environment: string | null;
  window_minutes: number;
  generated_at: string;
  latest_id: number | null;
  events: TrafficEvent[];
  summary: {
    total: number;
    failed: number;
    success_rate: number | null;
    p50_ms: number | null;
    p95_ms: number | null;
    per_minute: number[];
    failed_per_minute: number[];
    truncated: boolean;
  };
  endpoints: TrafficEndpoint[];
  apps: TrafficApp[];
  problems: TrafficProblem[];
};
