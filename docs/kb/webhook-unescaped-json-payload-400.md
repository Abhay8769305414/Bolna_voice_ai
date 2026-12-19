# Runbook: `webhook-unescaped-json-payload-400`

- **Error Code:** `WEBHOOK_400_BAD_JSON`
- **Sample Ticket:** `TKT-1003` (linked call: `call_0003`)
- **Severity:** `P1`
- **Failing Component:** Post-Call Webhook Dispatcher (`webhook_events.status_code = 400`)

## Symptoms
- Voice calls themselves complete normally (`calls.status = 'completed'`), yet the client's ingestion endpoint rejects webhook deliveries with HTTP `400 Bad Request` across all 3 retries (`retries = 3`).
- `webhook_events.response_body` reports `Invalid JSON: unexpected token in customer_name field`.
- Affected records have double quotes or special characters inside `calls.customer_name` (for example `First "Nickname" Last`).

## Exact Diagnostic SQL Query
```sql
SELECT w.id AS webhook_id,
       w.call_id,
       cl.name AS client_name,
       c.customer_name,
       w.status_code,
       w.retries,
       w.payload_json,
       w.response_body
FROM webhook_events w
JOIN calls c ON w.call_id = c.id
JOIN clients cl ON w.client_id = cl.id
WHERE w.status_code = 400
ORDER BY w.created_at DESC;
```

## Root Cause
The webhook payload builder interpolated `customer_name` via raw string formatting instead of a JSON encoder. Unescaped double quotes inside `customer_name` break the JSON string boundary, producing syntactically invalid JSON that fails `json.loads()` on the client's server.

## Verified Fix & Prevention
1. **Immediate Mitigation (verified via Webhook Replay):** Toggle `sanitize_json = true` (or escape inner quotes in `customer_name`) in `POST /api/webhooks/replay` to recover failed deliveries (`400 → 200`).
2. **Permanent Engineering Fix:** Replace string template interpolation in `Bolna-Webhook-Dispatcher` with `json.dumps()` / Pydantic `model_dump_json()`.
3. **Pre-Flight Schema Check:** Validate serialized webhook bodies before enqueueing HTTP delivery.
