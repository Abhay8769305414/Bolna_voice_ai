# VoiceTrace RCA Knowledge Base

Operational runbooks for recurring failure modes across Bolna's Voice AI pipeline (`Telephony → ASR → LLM → Tool Calls / Webhooks → TTS`).

| Error Code | Runbook | Sample Ticket | Failing Component | Severity |
| --- | --- | --- | --- | --- |
| `TELEPHONY_TTS_TIMEOUT` | [tts-latency-telephony-timeout.md](tts-latency-telephony-timeout.md) | `TKT-1001` | TTS / Telephony | `P0` |
| `OFF_SCRIPT_HALLUCINATION` | [hinglish-code-switch-guardrail-drift.md](hinglish-code-switch-guardrail-drift.md) | `TKT-1002` | LLM Guardrails | `P1` |
| `WEBHOOK_400_BAD_JSON` | [webhook-unescaped-json-payload-400.md](webhook-unescaped-json-payload-400.md) | `TKT-1003` | Webhook Serializer | `P1` |
| `ASR_TOOL_PARAM_INVALID` | [hinglish-asr-numeral-tool-validation.md](hinglish-asr-numeral-tool-validation.md) | `TKT-1004` | ASR / Tool Validation | `P1` |
| `V24_JSON_MODE_REGRESSION` | [agent-v24-disposition-schema-regression.md](agent-v24-disposition-schema-regression.md) | `TKT-1005` | Agent Config / Tool Schema | `P0` |
| `CRM_WEBHOOK_502_TIMEOUT` | [crm-webhook-1400-1500-ist-502-window.md](crm-webhook-1400-1500-ist-502-window.md) | `TKT-1006` | Upstream Client CRM | `P1` |
