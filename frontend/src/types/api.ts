/** Error envelope returned by every OBLIX API error. */
export type ApiErrorBody = {
  success: false;
  error: { code: string; message: string; details?: unknown };
  request_id: string | null;
};

export type Paginated<T> = {
  items: T[];
  total: number;
  page: number;
  page_size: number;
};

export type HealthResponse = {
  status: string;
  app: string;
  version: string;
  environment: string;
};

export type ReadinessResponse = { status: string; database: string };
