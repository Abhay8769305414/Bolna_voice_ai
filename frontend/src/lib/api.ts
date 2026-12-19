import type {
  CallDetailResponse,
  Priority,
  RcaGenerateRequest,
  RcaGenerateResponse,
  SandboxReproduceRequest,
  SandboxReproduceResponse,
  SqlQueryRequest,
  SqlQueryResponse,
  TicketStatus,
  TicketsResponse,
  WebhookReplayRequest,
  WebhookReplayResponse,
} from "./types";

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";

export class ApiError extends Error {
  status: number;
  offline: boolean;

  constructor(message: string, status = 0, offline = false) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.offline = offline;
  }
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      headers: {
        "Content-Type": "application/json",
        ...(init?.headers ?? {}),
      },
      cache: "no-store",
    });
  } catch {
    throw new ApiError(
      `Unable to reach FastAPI backend at ${API_BASE_URL}. Start uvicorn on port 8000.`,
      0,
      true
    );
  }

  if (!response.ok) {
    let detail = `HTTP ${response.status}`;
    try {
      const errBody = (await response.json()) as { detail?: string };
      if (errBody?.detail) {
        detail = errBody.detail;
      }
    } catch {
      // Ignore parse error on non-JSON error responses
    }
    throw new ApiError(detail, response.status, false);
  }

  return (await response.json()) as T;
}

export async function fetchTickets(filters?: {
  priority?: Priority | "";
  status?: TicketStatus | "";
  search?: string;
}): Promise<TicketsResponse> {
  const params = new URLSearchParams();
  if (filters?.priority) params.set("priority", filters.priority);
  if (filters?.status) params.set("status", filters.status);
  if (filters?.search?.trim()) params.set("search", filters.search.trim());
  const qs = params.toString();
  return requestJson<TicketsResponse>(`/api/tickets${qs ? `?${qs}` : ""}`);
}

export async function fetchCallDetail(callId: string): Promise<CallDetailResponse> {
  return requestJson<CallDetailResponse>(`/api/calls/${encodeURIComponent(callId)}`);
}

export async function runSqlQuery(payload: SqlQueryRequest): Promise<SqlQueryResponse> {
  return requestJson<SqlQueryResponse>("/api/sql/query", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function replayWebhook(
  payload: WebhookReplayRequest
): Promise<WebhookReplayResponse> {
  return requestJson<WebhookReplayResponse>("/api/webhooks/replay", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function reproduceSandbox(
  payload: SandboxReproduceRequest
): Promise<SandboxReproduceResponse> {
  return requestJson<SandboxReproduceResponse>("/api/sandbox/reproduce", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function generateRca(
  payload: RcaGenerateRequest
): Promise<RcaGenerateResponse> {
  return requestJson<RcaGenerateResponse>("/api/rca/generate", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}
