export type TicketStatus = "open" | "investigating" | "escalated" | "resolved";
export type Priority = "P0" | "P1" | "P2" | "P3";
export type UseCase = "collections" | "support" | "sales";
export type Direction = "inbound" | "outbound";
export type CallLanguage = "en" | "hinglish";
export type CallStatus = "completed" | "dropped" | "failed" | "escalated";
export type LanguageMode = "en" | "hinglish" | "multilingual";
export type Speaker = "agent" | "user" | "system";
export type TurnLanguage = "en" | "hi" | "hinglish";
export type ExecutionMode = "gemini_live" | "deterministic_fallback";
export type FailingComponent =
  | "telephony"
  | "asr"
  | "llm"
  | "tts"
  | "tool_call"
  | "webhook"
  | "config";

export interface TicketItem {
  id: string;
  client_id: string;
  client_name: string;
  call_id: string | null;
  subject: string;
  description: string;
  priority: Priority;
  status: TicketStatus;
  reported_at: string;
  assigned_to: string;
  rca_summary?: string | null;
}

export interface TicketsResponse {
  tickets: TicketItem[];
  total: number;
}

export interface CallDetail {
  id: string;
  client_id: string;
  client_name: string;
  agent_id: string;
  agent_name: string;
  agent_version: string;
  use_case: UseCase;
  customer_name: string;
  customer_phone: string;
  direction: Direction;
  language: CallLanguage;
  status: CallStatus;
  outcome: string;
  hangup_reason: string;
  error_code: string | null;
  started_at: string;
  ended_at: string;
  duration_ms: number;
  metadata: Record<string, unknown>;
}

export interface AgentDetail {
  id: string;
  name: string;
  version: string;
  use_case: UseCase;
  language_mode: LanguageMode;
  system_prompt: string;
  asr_provider: string;
  llm_model: string;
  tts_provider: string;
  tts_timeout_ms: number;
}

export interface CallTurnItem {
  id: string;
  call_id: string;
  turn_index: number;
  speaker: Speaker;
  language_detected: TurnLanguage;
  transcript: string;
  expected_intent?: string | null;
  telephony_ms: number;
  asr_ms: number;
  llm_ms: number;
  tts_ms: number;
  total_turn_ms: number;
  tool_name?: string | null;
  tool_args?: Record<string, unknown> | null;
  tool_result?: Record<string, unknown> | null;
  error_code?: string | null;
  log_line: string;
  created_at: string;
}

export interface WebhookEventItem {
  id: string;
  call_id: string;
  client_id: string;
  event_type: string;
  target_url: string;
  headers: Record<string, unknown>;
  payload_raw: string;
  payload_valid_json: boolean;
  status_code: number;
  response_body: string;
  latency_ms: number;
  retries: number;
  created_at: string;
}

export interface LatencySummary {
  avg_telephony_ms: number;
  avg_asr_ms: number;
  avg_llm_ms: number;
  avg_tts_ms: number;
  max_tts_ms: number;
  p95_turn_ms: number;
}

export interface RelatedTicketItem {
  id: string;
  subject: string;
  priority: string;
  status: string;
}

export interface CallDetailResponse {
  call: CallDetail;
  agent: AgentDetail;
  turns: CallTurnItem[];
  webhooks: WebhookEventItem[];
  latency_summary: LatencySummary;
  related_tickets: RelatedTicketItem[];
}

export interface SqlQueryRequest {
  sql: string;
  limit?: number;
}

export interface SqlQueryResponse {
  columns: string[];
  rows: unknown[][];
  row_count: number;
  truncated: boolean;
  execution_ms: number;
}

export interface WebhookReplayRequest {
  webhook_event_id: string;
  override_payload_raw?: string | null;
  override_headers?: Record<string, unknown> | null;
  sanitize_json?: boolean;
}

export interface WebhookReplayResponse {
  webhook_event_id: string;
  original_status_code: number;
  replay_status_code: number;
  payload_valid_json: boolean;
  validation_error: string | null;
  replayed_payload_raw: string;
  simulated_response_body: string;
  latency_ms: number;
  diff_notes: string;
}

export interface SandboxReproduceRequest {
  call_id: string;
  turn_index?: number | null;
  override_system_prompt?: string | null;
  override_asr_transcript?: string | null;
  override_tts_timeout_ms?: number | null;
  override_model?: string | null;
  simulate_user_message?: string | null;
}

export interface SandboxOriginalOutcome {
  transcript: string;
  error_code: string | null;
  off_script: boolean;
  tool_call: Record<string, unknown> | null;
}

export interface SandboxReproducedOutcome {
  agent_response: string;
  language_detected: TurnLanguage;
  off_script: boolean;
  tool_call: Record<string, unknown> | null;
  estimated_tts_ms: number;
  passed: boolean;
  notes: string;
}

export interface SandboxReproduceResponse {
  call_id: string;
  mode: ExecutionMode;
  original_outcome: SandboxOriginalOutcome;
  reproduced_outcome: SandboxReproducedOutcome;
}

export interface RcaGenerateRequest {
  ticket_id?: string | null;
  call_id: string;
  analyst_notes?: string | null;
  sql_evidence?: string[];
  audience?: "both" | "client" | "engineering";
}

export interface EngineeringEscalation {
  summary: string;
  repro_steps: string[];
  recommended_fix: string;
  affected_scope: string;
}

export interface RcaGenerateResponse {
  call_id: string;
  ticket_id: string | null;
  mode: ExecutionMode;
  title: string;
  severity: Priority;
  failing_component: FailingComponent;
  failing_turn_index: number | null;
  root_cause: string;
  evidence: string[];
  client_rca: string;
  engineering_escalation: EngineeringEscalation;
  kb_article_slug: string | null;
}
