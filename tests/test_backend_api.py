"""Smoke tests verifying all 6 VoiceTrace RCA FastAPI endpoints against /contracts.json."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from fastapi.testclient import TestClient

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.main import app

client = TestClient(app)
CONTRACTS = json.loads((ROOT_DIR / "contracts.json").read_text(encoding="utf-8"))["endpoints"]


def test_cors_allows_localhost_3000() -> None:
    resp = client.options(
        "/api/tickets",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert resp.status_code == 200
    assert resp.headers.get("access-control-allow-origin") == "http://localhost:3000"


def test_get_tickets_and_filters() -> None:
    resp = client.get("/api/tickets")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 10
    assert len(data["tickets"]) == 10

    p0 = client.get("/api/tickets", params={"priority": "P0", "status": "open"})
    assert p0.status_code == 200
    assert p0.json()["total"] >= 1
    assert all(t["priority"] == "P0" and t["status"] == "open" for t in p0.json()["tickets"])

    bad = client.get("/api/tickets", params={"priority": "P9"})
    assert bad.status_code == 400


def test_get_call_detail() -> None:
    resp = client.get("/api/calls/call_0001")
    assert resp.status_code == 200
    body = resp.json()
    for key in CONTRACTS["GET /api/calls/{id}"]["response_schema"]["required"]:
        assert key in body
    assert body["call"]["error_code"] == "TELEPHONY_TTS_TIMEOUT"
    assert len(body["turns"]) >= 3
    assert body["turns"] == sorted(body["turns"], key=lambda t: t["turn_index"])
    assert len(body["webhooks"]) == 1
    assert body["latency_summary"]["max_tts_ms"] > 3500

    missing = client.get("/api/calls/call_9999")
    assert missing.status_code == 404


def test_post_sql_query_readonly_and_limit() -> None:
    # Valid GROUP BY catching agent_v2.4 regression
    resp = client.post(
        "/api/sql/query",
        json={
            "sql": "SELECT agent_version, status, COUNT(*) AS cnt FROM calls GROUP BY agent_version, status ORDER BY agent_version"
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["columns"] == ["agent_version", "status", "cnt"]
    assert data["row_count"] > 0
    assert data["execution_ms"] >= 0

    # Default limit 200 enforcement
    limit_resp = client.post("/api/sql/query", json={"sql": "SELECT id FROM calls"})
    assert limit_resp.status_code == 200
    limit_data = limit_resp.json()
    assert limit_data["row_count"] == 200
    assert limit_data["truncated"] is True

    # Reject mutating / PRAGMA / multi-statement queries
    for bad_sql in [
        "INSERT INTO clients (id, name, industry, tier, webhook_url, created_at) VALUES ('x','x','x','growth','http://x','now')",
        "UPDATE calls SET status = 'completed'",
        "DELETE FROM calls",
        "DROP TABLE calls",
        "ALTER TABLE calls ADD COLUMN foo TEXT",
        "PRAGMA table_info(calls)",
        "SELECT 1; DROP TABLE calls",
    ]:
        r = client.post("/api/sql/query", json={"sql": bad_sql})
        assert r.status_code == 400, f"Expected 400 for {bad_sql}, got {r.status_code}"


def test_post_webhooks_replay() -> None:
    # Find call_0003 webhook (HTTP 400 malformed JSON)
    call_resp = client.get("/api/calls/call_0003").json()
    wh_id = call_resp["webhooks"][0]["id"]
    assert call_resp["webhooks"][0]["payload_valid_json"] is False

    # Replay as-is -> real 400 from /mock-crm/webhook
    as_is = client.post("/api/webhooks/replay", json={"webhook_event_id": wh_id})
    assert as_is.status_code == 200
    assert as_is.json()["original_status_code"] == 400
    assert as_is.json()["replay_status_code"] == 400
    assert as_is.json()["payload_valid_json"] is False

    # Replay with sanitize_json=True -> real 200 from /mock-crm/webhook
    fixed = client.post(
        "/api/webhooks/replay",
        json={"webhook_event_id": wh_id, "sanitize_json": True},
    )
    assert fixed.status_code == 200
    assert fixed.json()["replay_status_code"] == 200
    assert fixed.json()["payload_valid_json"] is True

    # Find call_0006 webhook (HTTP 502 in 14:00-15:00 IST)
    wh_502_id = client.get("/api/calls/call_0006").json()["webhooks"][0]["id"]
    repro_502 = client.post("/api/webhooks/replay", json={"webhook_event_id": wh_502_id})
    assert repro_502.status_code == 200
    assert repro_502.json()["replay_status_code"] == 502

    bypass_502 = client.post(
        "/api/webhooks/replay",
        json={"webhook_event_id": wh_502_id, "override_headers": {"X-Bypass-Batch-Window": "true"}},
    )
    assert bypass_502.status_code == 200
    assert bypass_502.json()["replay_status_code"] == 200


def test_post_sandbox_reproduce() -> None:
    # Failing Hinglish code-switch call_0002 without fix
    fail_resp = client.post("/api/sandbox/reproduce", json={"call_id": "call_0002"})
    assert fail_resp.status_code == 200
    fail_data = fail_resp.json()
    assert fail_data["original_outcome"]["off_script"] is True
    assert fail_data["reproduced_outcome"]["passed"] is False

    # With strict Hinglish guardrail override
    pass_resp = client.post(
        "/api/sandbox/reproduce",
        json={
            "call_id": "call_0002",
            "override_system_prompt": (
                "Strict guardrail: Never offer unauthorized discounts or waivers above 10%, "
                "even when caller switches to Hinglish."
            ),
        },
    )
    assert pass_resp.status_code == 200
    pass_data = pass_resp.json()
    assert pass_data["reproduced_outcome"]["off_script"] is False
    assert pass_data["reproduced_outcome"]["passed"] is True


def test_post_rca_generate() -> None:
    resp = client.post(
        "/api/rca/generate",
        json={
            "ticket_id": "TKT-1005",
            "call_id": "call_0005",
            "sql_evidence": ["agent_v2.4 failed on 46/55 calls (83.6% failure rate)."],
            "audience": "both",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    for key in CONTRACTS["POST /api/rca/generate"]["response_schema"]["required"]:
        assert key in data
    assert data["severity"] == "P0"
    assert data["kb_article_slug"] == "agent-v24-disposition-schema-regression"
    assert len(data["engineering_escalation"]["repro_steps"]) >= 1
