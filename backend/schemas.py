"""Pydantic request and response schemas aligned with /contracts.json."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

TicketStatus = Literal["open", "investigating", "escalated", "resolved"]
Priority = Literal["P0", "P1", "P2", "P3"]
UseCase = Literal["collections", "support", "sales"]
Direction = Literal["inbound", "outbound"]
CallLanguage = Literal["en", "hinglish"]
CallStatus = Literal["completed", "dropped", "failed", "escalated"]
LanguageMode = Literal["en", "hinglish", "multilingual"]
Speaker = Literal["agent", "user", "system"]
TurnLanguage = Literal["en", "hi", "hinglish"]
ExecutionMode = Literal["gemini_live", "deterministic_fallback"]
FailingComponent = Literal["telephony", "asr", "llm", "tts", "tool_call", "webhook", "config"]


class TicketItem(BaseModel):
    id: str
    client_id: str
    client_name: str
    call_id: str | None
    subject: str
    description: str
    priority: Priority
    status: TicketStatus
    reported_at: str
    assigned_to: str
    rca_summary: str | None = None


class TicketsResponse(BaseModel):
    tickets: list[TicketItem]
    total: int = Field(ge=0)


class CallDetail(BaseModel):
    id: str
    client_id: str
    client_name: str
    agent_id: str
    agent_name: str
    agent_version: str
    use_case: UseCase
    customer_name: str
    customer_phone: str
    direction: Direction
    language: CallLanguage
    status: CallStatus
    outcome: str
    hangup_reason: str
    error_code: str | None
    started_at: str
    ended_at: str
    duration_ms: int = Field(ge=0)
    metadata: dict[str, Any]


class AgentDetail(BaseModel):
    id: str
    name: str
    version: str
    use_case: UseCase
    language_mode: LanguageMode
    system_prompt: str
    asr_provider: str
    llm_model: str
    tts_provider: str
    tts_timeout_ms: int


class CallTurnItem(BaseModel):
    id: str
    call_id: str
    turn_index: int
    speaker: Speaker
    language_detected: TurnLanguage
    transcript: str
    expected_intent: str | None = None
    telephony_ms: int
    asr_ms: int
    llm_ms: int
    tts_ms: int
    total_turn_ms: int
    tool_name: str | None = None
    tool_args: dict[str, Any] | None = None
    tool_result: dict[str, Any] | None = None
    error_code: str | None = None
    log_line: str
    created_at: str


class WebhookEventItem(BaseModel):
    id: str
    call_id: str
    client_id: str
    event_type: str
    target_url: str
    headers: dict[str, Any]
    payload_raw: str
    payload_valid_json: bool
    status_code: int
    response_body: str
    latency_ms: int
    retries: int
    created_at: str


class LatencySummary(BaseModel):
    avg_telephony_ms: float
    avg_asr_ms: float
    avg_llm_ms: float
    avg_tts_ms: float
    max_tts_ms: int
    p95_turn_ms: float


class RelatedTicketItem(BaseModel):
    id: str
    subject: str
    priority: str
    status: str


class CallDetailResponse(BaseModel):
    call: CallDetail
    agent: AgentDetail
    turns: list[CallTurnItem]
    webhooks: list[WebhookEventItem]
    latency_summary: LatencySummary
    related_tickets: list[RelatedTicketItem]


class SqlQueryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sql: str = Field(min_length=1)
    limit: int = Field(default=200, ge=1, le=1000)


class SqlQueryResponse(BaseModel):
    columns: list[str]
    rows: list[list[Any]]
    row_count: int = Field(ge=0)
    truncated: bool
    execution_ms: float = Field(ge=0)


class WebhookReplayRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    webhook_event_id: str
    override_payload_raw: str | None = None
    override_headers: dict[str, Any] | None = None
    sanitize_json: bool = False


class WebhookReplayResponse(BaseModel):
    webhook_event_id: str
    original_status_code: int
    replay_status_code: int
    payload_valid_json: bool
    validation_error: str | None
    replayed_payload_raw: str
    simulated_response_body: str
    latency_ms: int
    diff_notes: str


class SandboxReproduceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    call_id: str
    turn_index: int | None = None
    override_system_prompt: str | None = None
    override_asr_transcript: str | None = None
    override_tts_timeout_ms: int | None = Field(default=None, ge=500, le=15000)
    override_model: str | None = None
    simulate_user_message: str | None = None


class SandboxOriginalOutcome(BaseModel):
    transcript: str
    error_code: str | None
    off_script: bool
    tool_call: dict[str, Any] | None


class SandboxReproducedOutcome(BaseModel):
    agent_response: str
    language_detected: TurnLanguage
    off_script: bool
    tool_call: dict[str, Any] | None
    estimated_tts_ms: int
    passed: bool
    notes: str


class SandboxReproduceResponse(BaseModel):
    call_id: str
    mode: ExecutionMode
    original_outcome: SandboxOriginalOutcome
    reproduced_outcome: SandboxReproducedOutcome


class RcaGenerateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ticket_id: str | None = None
    call_id: str
    analyst_notes: str | None = None
    sql_evidence: list[str] | None = None
    audience: Literal["both", "client", "engineering"] = "both"


class EngineeringEscalation(BaseModel):
    summary: str
    repro_steps: list[str]
    recommended_fix: str
    affected_scope: str


class RcaGenerateResponse(BaseModel):
    call_id: str
    ticket_id: str | None
    mode: ExecutionMode
    title: str
    severity: Priority
    failing_component: FailingComponent
    failing_turn_index: int | None
    root_cause: str
    evidence: list[str]
    client_rca: str
    engineering_escalation: EngineeringEscalation
    kb_article_slug: str | None
