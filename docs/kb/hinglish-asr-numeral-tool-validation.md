# Runbook: `hinglish-asr-numeral-tool-validation`

- **Error Code:** `ASR_TOOL_PARAM_INVALID`
- **Sample Ticket:** `TKT-1004` (linked call: `call_0004`)
- **Severity:** `P1`
- **Failing Component:** ASR Inverse Text Normalization (ITN) / Tool Call Validation

## Symptoms
- Collections/fintech calls fail (`status = 'failed'`, `outcome = 'tool_error'`) right after the caller states a payment amount in Hinglish (e.g. `"saade paanch hazaar rupaye"`).
- User turn has `error_code = 'ASR_LOW_CONFIDENCE_NUMERAL'` with low confidence (`0.52`).
- Following agent turn invokes `create_payment_link` with string `"amount": "saade paanch hazaar"` and receives HTTP `422` `VALIDATION_ERROR: 'amount' must be positive integer INR`.

## Exact Diagnostic SQL Query
```sql
SELECT c.id AS call_id,
       cl.name AS client_name,
       a.asr_provider,
       ct.turn_index,
       ct.transcript,
       ct.tool_name,
       ct.tool_args_json,
       ct.tool_result_json
FROM call_turns ct
JOIN calls c ON ct.call_id = c.id
JOIN clients cl ON c.client_id = cl.id
JOIN agents a ON c.agent_id = a.id
WHERE c.error_code = 'ASR_TOOL_PARAM_INVALID'
  AND ct.error_code IS NOT NULL
ORDER BY c.id ASC, ct.turn_index ASC;
```

## Root Cause
The ASR engine emitted spoken Hinglish number words verbatim instead of normalized digits (`5500`), and the LLM forwarded the raw string directly into `create_payment_link.amount`, violating the integer schema enforced by the payment API.

## Verified Fix & Prevention
1. **Prompt & Transcript Normalization (verified in Sandbox):** Instruct the agent to convert spoken Hindi/Hinglish currency phrases (`saade paanch hazaar` → `5500`) into integer INR and confirm the numeric amount before invoking `create_payment_link`.
2. **ASR ITN:** Enable Indian-English/Hinglish Inverse Text Normalization on `asr_provider` streams.
3. **Tool Pre-Validator:** Add a deterministic Hinglish numeral parser in the tool adapter layer prior to external API calls.
