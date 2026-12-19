-- VoiceTrace RCA SQLite Schema
PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS support_tickets;
DROP TABLE IF EXISTS webhook_events;
DROP TABLE IF EXISTS call_turns;
DROP TABLE IF EXISTS calls;
DROP TABLE IF EXISTS agents;
DROP TABLE IF EXISTS clients;

CREATE TABLE clients (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    industry TEXT NOT NULL,
    tier TEXT NOT NULL CHECK (tier IN ('enterprise', 'growth')),
    webhook_url TEXT NOT NULL,
    timezone TEXT NOT NULL DEFAULT 'Asia/Kolkata',
    created_at TEXT NOT NULL
);

CREATE TABLE agents (
    id TEXT PRIMARY KEY,
    client_id TEXT NOT NULL REFERENCES clients(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    use_case TEXT NOT NULL CHECK (use_case IN ('collections', 'support', 'sales')),
    version TEXT NOT NULL,
    language_mode TEXT NOT NULL CHECK (language_mode IN ('en', 'hinglish', 'multilingual')),
    system_prompt TEXT NOT NULL,
    asr_provider TEXT NOT NULL,
    llm_model TEXT NOT NULL,
    tts_provider TEXT NOT NULL,
    tts_timeout_ms INTEGER NOT NULL DEFAULT 3500,
    created_at TEXT NOT NULL
);

CREATE TABLE calls (
    id TEXT PRIMARY KEY,
    client_id TEXT NOT NULL REFERENCES clients(id) ON DELETE CASCADE,
    agent_id TEXT NOT NULL REFERENCES agents(id) ON DELETE CASCADE,
    agent_version TEXT NOT NULL,
    use_case TEXT NOT NULL CHECK (use_case IN ('collections', 'support', 'sales')),
    customer_name TEXT NOT NULL,
    customer_phone TEXT NOT NULL,
    direction TEXT NOT NULL CHECK (direction IN ('inbound', 'outbound')),
    language TEXT NOT NULL CHECK (language IN ('en', 'hinglish')),
    status TEXT NOT NULL CHECK (status IN ('completed', 'dropped', 'failed', 'escalated')),
    outcome TEXT NOT NULL,
    hangup_reason TEXT NOT NULL,
    error_code TEXT,
    started_at TEXT NOT NULL,
    ended_at TEXT NOT NULL,
    duration_ms INTEGER NOT NULL,
    metadata_json TEXT NOT NULL
);

CREATE TABLE call_turns (
    id TEXT PRIMARY KEY,
    call_id TEXT NOT NULL REFERENCES calls(id) ON DELETE CASCADE,
    turn_index INTEGER NOT NULL,
    speaker TEXT NOT NULL CHECK (speaker IN ('agent', 'user', 'system')),
    language_detected TEXT NOT NULL CHECK (language_detected IN ('en', 'hi', 'hinglish')),
    transcript TEXT NOT NULL,
    expected_intent TEXT,
    telephony_ms INTEGER NOT NULL DEFAULT 0,
    asr_ms INTEGER NOT NULL DEFAULT 0,
    llm_ms INTEGER NOT NULL DEFAULT 0,
    tts_ms INTEGER NOT NULL DEFAULT 0,
    tool_name TEXT,
    tool_args_json TEXT,
    tool_result_json TEXT,
    error_code TEXT,
    log_line TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE webhook_events (
    id TEXT PRIMARY KEY,
    call_id TEXT NOT NULL REFERENCES calls(id) ON DELETE CASCADE,
    client_id TEXT NOT NULL REFERENCES clients(id) ON DELETE CASCADE,
    event_type TEXT NOT NULL,
    target_url TEXT NOT NULL,
    headers_json TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    status_code INTEGER NOT NULL,
    response_body TEXT NOT NULL,
    latency_ms INTEGER NOT NULL,
    retries INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE support_tickets (
    id TEXT PRIMARY KEY,
    client_id TEXT NOT NULL REFERENCES clients(id) ON DELETE CASCADE,
    call_id TEXT REFERENCES calls(id) ON DELETE SET NULL,
    subject TEXT NOT NULL,
    description TEXT NOT NULL,
    priority TEXT NOT NULL CHECK (priority IN ('P0', 'P1', 'P2', 'P3')),
    status TEXT NOT NULL CHECK (status IN ('open', 'investigating', 'escalated', 'resolved')),
    reported_at TEXT NOT NULL,
    assigned_to TEXT NOT NULL DEFAULT 'Voice AI Analyst',
    rca_summary TEXT
);

CREATE INDEX idx_agents_client ON agents(client_id);
CREATE INDEX idx_agents_version ON agents(version);
CREATE INDEX idx_calls_client ON calls(client_id);
CREATE INDEX idx_calls_agent ON calls(agent_id);
CREATE INDEX idx_calls_version_status ON calls(agent_version, status);
CREATE INDEX idx_calls_started_at ON calls(started_at);
CREATE INDEX idx_calls_error_code ON calls(error_code);
CREATE INDEX idx_turns_call_order ON call_turns(call_id, turn_index);
CREATE INDEX idx_turns_error_code ON call_turns(error_code);
CREATE INDEX idx_webhooks_call ON webhook_events(call_id);
CREATE INDEX idx_webhooks_status_time ON webhook_events(status_code, created_at);
CREATE INDEX idx_tickets_status_priority ON support_tickets(status, priority);
