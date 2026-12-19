# Runbook: `hinglish-code-switch-guardrail-drift`

- **Error Code:** `OFF_SCRIPT_HALLUCINATION`
- **Sample Ticket:** `TKT-1002` (linked call: `call_0002`)
- **Severity:** `P1`
- **Failing Component:** LLM Multilingual Policy Adherence

## Symptoms
- Call begins cleanly in English (`language_detected = 'en'`).
- On Turn 2, the caller switches mid-sentence to Hinglish (`language_detected = 'hinglish'`) with a strong price or fee objection (e.g. asking for a 40% discount).
- On Turn 3, the agent deviates from policy and invents an unauthorized offer (e.g. approving a 40% waiver or 2 free months), triggering `status = 'escalated'`, `outcome = 'off_script'`, and `hangup_reason = 'llm_guardrail_abort'`.

## Exact Diagnostic SQL Query
```sql
SELECT c.id AS call_id,
       cl.name AS client_name,
       c.agent_version,
       ct.turn_index,
       ct.language_detected,
       ct.transcript,
       ct.log_line
FROM call_turns ct
JOIN calls c ON ct.call_id = c.id
JOIN clients cl ON c.client_id = cl.id
WHERE ct.error_code = 'OFF_SCRIPT_HALLUCINATION'
ORDER BY c.id ASC;
```

## Root Cause
English-only policy instructions in the system prompt fail to constrain the LLM reliably when the conversation code-switches mid-turn into Hinglish. Under conversational pressure in a secondary language mix, the model prioritizes helpfulness over the English-phrased discount cap.

## Verified Fix & Prevention
1. **Cross-Lingual Guardrails (verified in Sandbox):** Add explicit Hinglish policy boundaries and refusal examples directly in `agents.system_prompt` (e.g. enforcing the 10% maximum scholarship/discount ceiling across English, Hindi, and Hinglish turns).
2. **Deterministic Output Check:** Run a lightweight post-generation guardrail checking numeric discount/waiver percentages against client-configured caps before TTS synthesis.
3. **Regression Suite:** Include English-to-Hinglish adversarial code-switch prompts in pre-release evaluation.
