# VoiceTrace RCA

**VoiceTrace RCA** is an enterprise Voice AI debugging, SQL hypothesis-testing, webhook replay, and structured Root-Cause Analysis (RCA) workbench built for investigating multi-stage production failures across **Telephony → ASR → LLM → Tool Calls / Webhooks → TTS**.

Designed around realistic Indian enterprise deployments (NBFC collections, fintech recovery, e-commerce/healthcare support, and EdTech/insurance sales in **English & Hinglish**), it ships with a seeded SQLite telemetry dataset (`540` calls, `2,076` turns, `540` webhook events, `10` support tickets), a strict read-only SQL runner, a live mock CRM webhook replayer, a Gemini-powered prompt sandbox (with deterministic offline fallback), and dual-audience RCA synthesis.

---

## Architecture

```text
Caller ──▶ Telephony (SIP/RTP) ──▶ ASR (English / Hinglish) ──▶ LLM + Tool Calls ──▶ TTS ──▶ Caller
                 │                         │                         │                  │
                 ▼                         ▼                         ▼                  ▼
           call_turns (telephony_ms, asr_ms, llm_ms, tts_ms, transcript, error_code)
                                           │
                                           ▼
                       webhook_events (headers, payload_json, status_code, retries)
                                           │
          ┌────────────────────────────────┼────────────────────────────────┐
          ▼                                ▼                                ▼
   FastAPI Backend (/backend)      SQLite (voicetrace.db)        Next.js Workbench (/frontend)
   - GET  /api/tickets             - Read-only SQL authorizer    - Ticket Triage Queue
   - GET  /api/calls/{id}          - 6 planted failure modes     - Split-Screen Call Inspector
   - POST /api/sql/query           - 540 calls / 2,076 turns     - SQL Hypothesis Workbench
   - POST /api/webhooks/replay                                   - Webhook Replay, Sandbox & RCA
   - POST /api/sandbox/reproduce
   - POST /api/rca/generate
```

### Planted Failure Modes & Runbooks

| Ticket | Error Code | Failure Mode | KB Runbook |
| --- | --- | --- | --- |
| `TKT-1001` | `TELEPHONY_TTS_TIMEOUT` | Silent call drop (`tts_ms > 3500` causing SIP RTP timeout) | [`tts-latency-telephony-timeout.md`](docs/kb/tts-latency-telephony-timeout.md) |
| `TKT-1002` | `OFF_SCRIPT_HALLUCINATION` | Unauthorized 40% discount on mid-sentence EN→Hinglish switch | [`hinglish-code-switch-guardrail-drift.md`](docs/kb/hinglish-code-switch-guardrail-drift.md) |
| `TKT-1003` | `WEBHOOK_400_BAD_JSON` | Webhook HTTP 400 from unescaped quotes in `customer_name` | [`webhook-unescaped-json-payload-400.md`](docs/kb/webhook-unescaped-json-payload-400.md) |
| `TKT-1004` | `ASR_TOOL_PARAM_INVALID` | Hinglish numeral (`saade paanch hazaar`) breaking payment tool | [`hinglish-asr-numeral-tool-validation.md`](docs/kb/hinglish-asr-numeral-tool-validation.md) |
| `TKT-1005` | `V24_JSON_MODE_REGRESSION` | Systemic `agent_v2.4` schema failure (`46/55` calls) | [`agent-v24-disposition-schema-regression.md`](docs/kb/agent-v24-disposition-schema-regression.md) |
| `TKT-1006` | `CRM_WEBHOOK_502_TIMEOUT` | Transient HTTP 502 CRM timeouts strictly in `14:00–15:00` IST | [`crm-webhook-1400-1500-ist-502-window.md`](docs/kb/crm-webhook-1400-1500-ist-502-window.md) |

See the full [Knowledge Base Index](docs/kb/INDEX.md) for diagnostic SQL queries and remediation playbooks.

---

## Local Setup (2 Commands)

1. **Configure `.env` (optional for live Gemini):**
   ```powershell
   Copy-Item .env.example .env
   # Add your GEMINI_API_KEY in .env (or leave unset to use deterministic fallback mode)
   ```
   *(Optional: re-seed `voicetrace.db` anytime with `py -3.11 data/seed_data.py`)*

2. **Start Backend & Frontend (2 PowerShell terminals):**
   ```powershell
   # Terminal 1 — FastAPI backend (http://127.0.0.1:8000)
   cd "backend"
   py -3.11 -m pip install -r requirements.txt
   py -3.11 -m uvicorn main:app --host 127.0.0.1 --port 8000

   # Terminal 2 — Next.js analyst workbench (http://localhost:3000)
   cd "frontend"
   npm install
   npm run dev
   ```

---

## 3-Minute Demo Walkthrough (`TKT-1003` Investigation)

Follow this end-to-end analyst workflow to trace an enterprise client webhook outage from symptom to verified fix:

1. **Pick up `TKT-1003` in the Ticket Triage Queue (0:30):**
   - Open `http://localhost:3000` and filter by `P1` / `open`.
   - Click **`TKT-1003`** (*"Post-call webhooks failing with HTTP 400 for certain customer records"*), which opens linked call **`call_0003`** directly in the **Split-Screen Call Inspector**.

2. **Inspect Call & Pipeline Waterfall (1:00):**
   - In the left pane, notice every English/Hinglish turn completed cleanly (`status = completed`) and no turn has an `error_code`.
   - In the right pane, check the KPI strip: `telephony_ms`, `asr_ms`, `llm_ms`, and `tts_ms` are all normal (`< 700 ms`), while **Webhooks** flags **`HTTP 400`**.

3. **Test Fleet-Wide Scope in the SQL Workbench (1:30):**
   - Switch to **SQL Workbench** and click **"Malformed HTTP 400 webhooks"**.
   - The read-only query returns **10** affected deliveries across clients—every single one has unescaped double quotes inside `customer_name` (e.g. `First "Nickname" Last`).
   - Click **Pin Result to RCA** to attach the fleet scope evidence.

4. **Reproduce & Verify Fix via Webhook Replay (2:15):**
   - Open **Replay, Sandbox & RCA → Webhook Replay** for `call_0003`.
   - Uncheck `sanitize_json` and click **Replay Against Mock CRM** → reproduces **`HTTP 400`** (`Invalid JSON: unexpected token in customer_name field`).
   - Enable **`sanitize_json`** and replay again → live status diff shows **`HTTP 400 → HTTP 200`** with `Valid JSON`.

5. **Generate Dual-View Client & Engineering RCA (3:00):**
   - Switch to the **RCA Generator** tab (with `TKT-1003` and your pinned SQL evidence attached) and click **Generate Client + Engineering RCA**.
   - Review and copy the **Client-Facing RCA** (clear explanation + remediation without raw internal jargon) and toggle to **Engineering Escalation** for reproduction steps, affected scope (`10` calls), recommended serializer fix (`json.dumps()`), and KB link `webhook-unescaped-json-payload-400`.

---

## Verification

- **Backend API smoke tests (`tests/test_backend_api.py`):**
  ```powershell
  py -3.11 -m pytest tests/test_backend_api.py -v
  ```
- **Frontend typecheck & production build:**
  ```powershell
  cd frontend
  npx tsc --noEmit
  npm run build
  ```
