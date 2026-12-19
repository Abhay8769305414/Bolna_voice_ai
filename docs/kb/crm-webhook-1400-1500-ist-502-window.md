# Runbook: `crm-webhook-1400-1500-ist-502-window`

- **Error Code:** `CRM_WEBHOOK_502_TIMEOUT`
- **Sample Ticket:** `TKT-1006` (linked call: `call_0006`)
- **Severity:** `P1`
- **Failing Component:** Upstream Client CRM Gateway (14:00–15:00 IST Window)

## Symptoms
- Calls complete cleanly (`calls.status = 'completed'`), and webhooks succeed (`200 OK`, `95–340 ms`) throughout the morning and evening.
- Every CRM webhook dispatched between `14:00` and `14:59` IST times out at `~10,000 ms` with `HTTP 502 Bad Gateway` and exhausts all 3 immediate retries (`retries = 3`).

## Exact Diagnostic SQL Query
```sql
SELECT substr(w.created_at, 12, 2) AS ist_hour,
       w.status_code,
       COUNT(*) AS webhook_count,
       ROUND(AVG(w.latency_ms), 0) AS avg_latency_ms,
       MAX(w.retries) AS max_retries
FROM webhook_events w
GROUP BY ist_hour, w.status_code
HAVING w.status_code = 502 OR ist_hour IN ('13', '14', '15')
ORDER BY ist_hour ASC, w.status_code ASC;
```

## Root Cause
All 16 `502` failures cluster strictly inside IST hour `14` (`14:00–14:59+05:30`), pointing to an upstream client CRM batch job, DB lock, or gateway rate-limit window on the receiving side rather than a persistent Bolna payload defect. Because Bolna's immediate retry policy completes within seconds, all 3 retries hit the same degraded window.

## Verified Fix & Prevention
1. **Verification (via Webhook Replay):** Replaying an affected webhook with `X-Bypass-Batch-Window: true` (simulating delivery outside `14:00–15:00` IST) succeeds immediately (`502 → 200`).
2. **Client Action:** Coordinate with the client's infra team to inspect scheduled 2–3 PM IST CRM sync jobs or scale gateway timeouts.
3. **Platform Resilience:** Route `502`/`504` webhook failures into a dead-letter queue with 15-minute exponential backoff so retries span past transient 1-hour maintenance/batch windows.
