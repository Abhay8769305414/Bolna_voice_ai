"""VoiceTrace RCA FastAPI application."""

from __future__ import annotations

import json
import math
import sqlite3
import sys
import time
from pathlib import Path
from typing import Any

import httpx
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.database import execute_readonly_sql, get_connection
from backend.schemas import (
    CallDetailResponse,
    RcaGenerateRequest,
    RcaGenerateResponse,
    SandboxReproduceRequest,
    SandboxReproduceResponse,
    SqlQueryRequest,
    SqlQueryResponse,
    TicketsResponse,
    WebhookReplayRequest,
    WebhookReplayResponse,
)
from backend.services import (
    run_rca_generate,
    run_sandbox_reproduce,
    sanitize_malformed_json,
    validate_json_payload,
)

VALID_TICKET_STATUSES = {"open", "investigating", "escalated", "resolved"}
VALID_PRIORITIES = {"P0", "P1", "P2", "P3"}

app = FastAPI(
    title="VoiceTrace RCA API",
    version="1.0.0",
    description="Voice AI call debugging, read-only SQL hypothesis runner, webhook replay, and RCA workbench.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _load_call_bundle(call_id: str) -> dict[str, Any]:
    """Load call, client, agent, turns, webhooks, and related tickets from SQLite."""
    with get_connection(readonly=True) as conn:
        call_row = conn.execute(
            """
            SELECT c.*, cl.name AS client_name, a.name AS agent_name
            FROM calls c
            JOIN clients cl ON c.client_id = cl.id
            JOIN agents a ON c.agent_id = a.id
            WHERE c.id = ?
            """,
            (call_id,),
        ).fetchone()
        if not call_row:
            raise HTTPException(status_code=404, detail="Call not found")

        agent_row = conn.execute("SELECT * FROM agents WHERE id = ?", (call_row["agent_id"],)).fetchone()
        turn_rows = conn.execute(
            "SELECT * FROM call_turns WHERE call_id = ? ORDER BY turn_index ASC",
            (call_id,),
        ).fetchall()
        webhook_rows = conn.execute(
            "SELECT * FROM webhook_events WHERE call_id = ? ORDER BY created_at ASC",
            (call_id,),
        ).fetchall()
        ticket_rows = conn.execute(
            "SELECT id, subject, priority, status FROM support_tickets WHERE call_id = ? ORDER BY reported_at DESC",
            (call_id,),
        ).fetchall()

    call_dict = {
        "id": call_row["id"],
        "client_id": call_row["client_id"],
        "client_name": call_row["client_name"],
        "agent_id": call_row["agent_id"],
        "agent_name": call_row["agent_name"],
        "agent_version": call_row["agent_version"],
        "use_case": call_row["use_case"],
        "customer_name": call_row["customer_name"],
        "customer_phone": call_row["customer_phone"],
        "direction": call_row["direction"],
        "language": call_row["language"],
        "status": call_row["status"],
        "outcome": call_row["outcome"],
        "hangup_reason": call_row["hangup_reason"],
        "error_code": call_row["error_code"],
        "started_at": call_row["started_at"],
        "ended_at": call_row["ended_at"],
        "duration_ms": call_row["duration_ms"],
        "metadata": json.loads(call_row["metadata_json"]),
    }

    agent_dict = {
        "id": agent_row["id"],
        "name": agent_row["name"],
        "version": agent_row["version"],
        "use_case": agent_row["use_case"],
        "language_mode": agent_row["language_mode"],
        "system_prompt": agent_row["system_prompt"],
        "asr_provider": agent_row["asr_provider"],
        "llm_model": agent_row["llm_model"],
        "tts_provider": agent_row["tts_provider"],
        "tts_timeout_ms": agent_row["tts_timeout_ms"],
    }

    turns: list[dict[str, Any]] = []
    for row in turn_rows:
        total_turn_ms = row["telephony_ms"] + row["asr_ms"] + row["llm_ms"] + row["tts_ms"]
        turns.append(
            {
                "id": row["id"],
                "call_id": row["call_id"],
                "turn_index": row["turn_index"],
                "speaker": row["speaker"],
                "language_detected": row["language_detected"],
                "transcript": row["transcript"],
                "expected_intent": row["expected_intent"],
                "telephony_ms": row["telephony_ms"],
                "asr_ms": row["asr_ms"],
                "llm_ms": row["llm_ms"],
                "tts_ms": row["tts_ms"],
                "total_turn_ms": total_turn_ms,
                "tool_name": row["tool_name"],
                "tool_args": json.loads(row["tool_args_json"]) if row["tool_args_json"] else None,
                "tool_result": json.loads(row["tool_result_json"]) if row["tool_result_json"] else None,
                "error_code": row["error_code"],
                "log_line": row["log_line"],
                "created_at": row["created_at"],
            }
        )

    webhooks: list[dict[str, Any]] = []
    for row in webhook_rows:
        valid_json, _ = validate_json_payload(row["payload_json"])
        webhooks.append(
            {
                "id": row["id"],
                "call_id": row["call_id"],
                "client_id": row["client_id"],
                "event_type": row["event_type"],
                "target_url": row["target_url"],
                "headers": json.loads(row["headers_json"]),
                "payload_raw": row["payload_json"],
                "payload_valid_json": valid_json,
                "status_code": row["status_code"],
                "response_body": row["response_body"],
                "latency_ms": row["latency_ms"],
                "retries": row["retries"],
                "created_at": row["created_at"],
            }
        )

    # Latency summary
    count = max(len(turns), 1)
    user_turns = [t for t in turns if t["speaker"] == "user"]
    agent_turns = [t for t in turns if t["speaker"] == "agent"]
    totals_sorted = sorted(t["total_turn_ms"] for t in turns) if turns else [0]
    p95_idx = max(0, min(len(totals_sorted) - 1, math.ceil(0.95 * len(totals_sorted)) - 1))

    latency_summary = {
        "avg_telephony_ms": round(sum(t["telephony_ms"] for t in turns) / count, 1),
        "avg_asr_ms": round(sum(t["asr_ms"] for t in user_turns) / max(len(user_turns), 1), 1),
        "avg_llm_ms": round(sum(t["llm_ms"] for t in agent_turns) / max(len(agent_turns), 1), 1),
        "avg_tts_ms": round(sum(t["tts_ms"] for t in agent_turns) / max(len(agent_turns), 1), 1),
        "max_tts_ms": max((t["tts_ms"] for t in turns), default=0),
        "p95_turn_ms": float(totals_sorted[p95_idx]),
    }

    related_tickets = [
        {
            "id": row["id"],
            "subject": row["subject"],
            "priority": row["priority"],
            "status": row["status"],
        }
        for row in ticket_rows
    ]

    return {
        "call": call_dict,
        "agent": agent_dict,
        "turns": turns,
        "webhooks": webhooks,
        "latency_summary": latency_summary,
        "related_tickets": related_tickets,
    }


@app.get("/")
def root() -> dict[str, Any]:
    return {
        "service": "VoiceTrace RCA API",
        "status": "ok",
        "docs_url": "/docs",
        "health_url": "/health",
        "frontend_url": "http://localhost:3000",
        "endpoints": [
            "GET /api/tickets",
            "GET /api/calls/{id}",
            "POST /api/sql/query",
            "POST /api/webhooks/replay",
            "POST /api/sandbox/reproduce",
            "POST /api/rca/generate",
        ],
    }


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/tickets", response_model=TicketsResponse)
def list_tickets(
    status: str | None = None,
    priority: str | None = None,
    client_id: str | None = None,
    search: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> TicketsResponse:
    if status is not None and status not in VALID_TICKET_STATUSES:
        raise HTTPException(status_code=400, detail="Invalid filter parameter")
    if priority is not None and priority not in VALID_PRIORITIES:
        raise HTTPException(status_code=400, detail="Invalid filter parameter")

    clauses: list[str] = []
    params: list[Any] = []
    if status:
        clauses.append("t.status = ?")
        params.append(status)
    if priority:
        clauses.append("t.priority = ?")
        params.append(priority)
    if client_id:
        clauses.append("t.client_id = ?")
        params.append(client_id)
    if search:
        clauses.append("(t.subject LIKE ? OR t.description LIKE ? OR cl.name LIKE ? OR t.id LIKE ?)")
        like = f"%{search}%"
        params.extend([like, like, like, like])

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

    with get_connection(readonly=True) as conn:
        total = conn.execute(
            f"""
            SELECT COUNT(*)
            FROM support_tickets t
            JOIN clients cl ON t.client_id = cl.id
            {where_sql}
            """,
            params,
        ).fetchone()[0]

        rows = conn.execute(
            f"""
            SELECT t.*, cl.name AS client_name
            FROM support_tickets t
            JOIN clients cl ON t.client_id = cl.id
            {where_sql}
            ORDER BY t.priority ASC, t.reported_at DESC
            LIMIT ? OFFSET ?
            """,
            [*params, limit, offset],
        ).fetchall()

    tickets = [
        {
            "id": r["id"],
            "client_id": r["client_id"],
            "client_name": r["client_name"],
            "call_id": r["call_id"],
            "subject": r["subject"],
            "description": r["description"],
            "priority": r["priority"],
            "status": r["status"],
            "reported_at": r["reported_at"],
            "assigned_to": r["assigned_to"],
            "rca_summary": r["rca_summary"],
        }
        for r in rows
    ]
    return TicketsResponse(tickets=tickets, total=total)


@app.get("/api/calls/{call_id}", response_model=CallDetailResponse)
def get_call_detail(call_id: str) -> CallDetailResponse:
    bundle = _load_call_bundle(call_id)
    return CallDetailResponse(**bundle)


@app.post("/api/sql/query", response_model=SqlQueryResponse)
def run_sql_query(payload: SqlQueryRequest) -> SqlQueryResponse:
    try:
        result = execute_readonly_sql(payload.sql, limit=payload.limit)
        return SqlQueryResponse(**result)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except sqlite3.Error as exc:
        raise HTTPException(status_code=422, detail=f"SQL syntax or execution error: {exc}") from exc


@app.post("/mock-crm/webhook")
async def mock_crm_webhook(request: Request):
    """Local mock CRM endpoint that validates JSON syntax and simulates 14:00-15:00 IST 502s."""
    sim_hour = request.headers.get("x-simulate-crm-hour")
    bypass = request.headers.get("x-bypass-batch-window", "").lower() == "true"
    if sim_hour == "14" and not bypass:
        return PlainTextResponse(
            content="<html>502 Bad Gateway: upstream CRM gateway timed out after 10000ms</html>",
            status_code=502,
        )

    raw_body = (await request.body()).decode("utf-8", errors="replace")
    try:
        parsed = json.loads(raw_body)
    except json.JSONDecodeError as exc:
        return JSONResponse(
            status_code=400,
            content={
                "error": "bad_request",
                "message": f"Invalid JSON: {exc.msg} at line {exc.lineno} col {exc.colno}",
            },
        )

    return JSONResponse(
        status_code=200,
        content={
            "received": True,
            "status": "ok",
            "event": parsed.get("event") if isinstance(parsed, dict) else None,
            "call_id": parsed.get("call_id") if isinstance(parsed, dict) else None,
        },
    )


@app.post("/api/webhooks/replay", response_model=WebhookReplayResponse)
async def replay_webhook(req: WebhookReplayRequest) -> WebhookReplayResponse:
    with get_connection(readonly=True) as conn:
        row = conn.execute(
            "SELECT * FROM webhook_events WHERE id = ?",
            (req.webhook_event_id,),
        ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Webhook event not found")

    original_payload = row["payload_json"]
    candidate_payload = req.override_payload_raw if req.override_payload_raw is not None else original_payload
    if req.sanitize_json:
        candidate_payload = sanitize_malformed_json(candidate_payload)

    valid_json, validation_err = validate_json_payload(candidate_payload)

    stored_headers = json.loads(row["headers_json"])
    merged_headers: dict[str, str] = {str(k): str(v) for k, v in stored_headers.items()}
    if req.override_headers:
        for k, v in req.override_headers.items():
            merged_headers[str(k)] = str(v)

    # Preserve 14:00-15:00 IST 502 behavior if replayed as-is without window bypass override
    if (
        row["status_code"] == 502
        and len(row["created_at"]) >= 13
        and row["created_at"][11:13] == "14"
        and "x-simulate-crm-hour" not in {k.lower() for k in merged_headers}
        and "x-bypass-batch-window" not in {k.lower() for k in merged_headers}
    ):
        merged_headers["X-Simulate-CRM-Hour"] = "14"

    start = time.perf_counter()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://mock-crm.local") as client:
        resp = await client.post(
            "/mock-crm/webhook",
            content=candidate_payload.encode("utf-8"),
            headers=merged_headers,
        )
    latency_ms = max(1, int((time.perf_counter() - start) * 1000))

    if resp.status_code == 200 and row["status_code"] != 200:
        if req.sanitize_json:
            diff_notes = "Sanitized unescaped quotes in JSON payload; mock CRM accepted replay with HTTP 200."
        elif req.override_payload_raw is not None:
            diff_notes = "Replayed edited JSON payload; mock CRM returned HTTP 200."
        else:
            diff_notes = "Replayed with bypassed 14:00-15:00 IST batch window; mock CRM returned HTTP 200."
    elif resp.status_code == 400:
        diff_notes = "Mock CRM rejected replay with HTTP 400 due to malformed JSON syntax."
    elif resp.status_code == 502:
        diff_notes = "Mock CRM timed out (HTTP 502) simulating 14:00-15:00 IST window; pass X-Bypass-Batch-Window: true to test outside window."
    else:
        diff_notes = f"Replay returned HTTP {resp.status_code} (original HTTP {row['status_code']})."

    return WebhookReplayResponse(
        webhook_event_id=row["id"],
        original_status_code=row["status_code"],
        replay_status_code=resp.status_code,
        payload_valid_json=valid_json,
        validation_error=validation_err,
        replayed_payload_raw=candidate_payload,
        simulated_response_body=resp.text,
        latency_ms=latency_ms,
        diff_notes=diff_notes,
    )


@app.post("/api/sandbox/reproduce", response_model=SandboxReproduceResponse)
def sandbox_reproduce(req: SandboxReproduceRequest) -> SandboxReproduceResponse:
    bundle = _load_call_bundle(req.call_id)
    try:
        result = run_sandbox_reproduce(
            call=bundle["call"],
            agent=bundle["agent"],
            turns=bundle["turns"],
            turn_index=req.turn_index,
            override_system_prompt=req.override_system_prompt,
            override_asr_transcript=req.override_asr_transcript,
            override_tts_timeout_ms=req.override_tts_timeout_ms,
            override_model=req.override_model,
            simulate_user_message=req.simulate_user_message,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Call or turn not found") from exc
    return SandboxReproduceResponse(**result)


@app.post("/api/rca/generate", response_model=RcaGenerateResponse)
def rca_generate(req: RcaGenerateRequest) -> RcaGenerateResponse:
    bundle = _load_call_bundle(req.call_id)
    ticket_dict: dict[str, Any] | None = None
    if req.ticket_id is not None:
        with get_connection(readonly=True) as conn:
            t_row = conn.execute(
                "SELECT * FROM support_tickets WHERE id = ?",
                (req.ticket_id,),
            ).fetchone()
        if not t_row:
            raise HTTPException(status_code=404, detail="Call or ticket not found")
        ticket_dict = dict(t_row)

    result = run_rca_generate(
        call=bundle["call"],
        agent=bundle["agent"],
        turns=bundle["turns"],
        webhooks=bundle["webhooks"],
        ticket=ticket_dict,
        analyst_notes=req.analyst_notes,
        sql_evidence=req.sql_evidence,
        audience=req.audience,
    )
    return RcaGenerateResponse(**result)
