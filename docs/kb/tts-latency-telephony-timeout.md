# Runbook: `tts-latency-telephony-timeout`

- **Error Code:** `TELEPHONY_TTS_TIMEOUT`
- **Sample Ticket:** `TKT-1001` (linked call: `call_0001`)
- **Severity:** `P0`
- **Failing Component:** TTS (`tts_ms > 3500`) → Telephony RTP Silence Timeout

## Symptoms
- Enterprise callers report 3.5–5 seconds of dead air mid-sentence followed by an abrupt call drop (`status = 'dropped'`, `outcome = 'silent_drop'`, `hangup_reason = 'telephony_tts_timeout'`).
- Preceding turns in the same call have normal TTS latency (`240–620 ms`), while the final agent turn reads a long, unchunked itemized breakdown or legal disclaimer.
- Call turn logs record `SIP BYE reason=RTP_SILENCE_TIMEOUT`.

## Exact Diagnostic SQL Query
```sql
SELECT c.id AS call_id,
       cl.name AS client_name,
       c.agent_version,
       ct.turn_index,
       ct.tts_ms,
       a.tts_timeout_ms,
       ct.telephony_ms,
       ct.error_code
FROM call_turns ct
JOIN calls c ON ct.call_id = c.id
JOIN clients cl ON c.client_id = cl.id
JOIN agents a ON c.agent_id = a.id
WHERE ct.tts_ms > a.tts_timeout_ms
ORDER BY ct.tts_ms DESC;
```

## Root Cause
When the LLM emits a single long, multi-clause paragraph (for example, itemizing principal, interest, penalties, GST, and RBI disclosures in one turn) without sentence-boundary streaming, non-streaming TTS synthesis exceeds `agents.tts_timeout_ms` (`3500 ms`). The SIP/telephony media gateway receives zero RTP audio frames past its timeout window and disconnects the call.

## Verified Fix & Prevention
1. **Prompt & Chunking Fix (verified in Sandbox):** Instruct the agent prompt to keep spoken responses concise (under 2 sentences per turn) and send detailed breakdowns asynchronously via WhatsApp/SMS.
2. **Streaming TTS:** Enable sentence-level TTS streaming (`max 140 chars/chunk`) so first-byte audio reaches telephony in `<600 ms`.
3. **Telephony Keepalive:** Emit comfort-noise RTP packets if synthesis exceeds `1500 ms` so carriers do not drop the media session.
