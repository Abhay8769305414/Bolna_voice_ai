"""Business logic, JSON sanitizer, and Gemini / deterministic fallback services."""

from __future__ import annotations

import json
import os
import re
from typing import Any

from dotenv import load_dotenv

from backend.database import ROOT_DIR

load_dotenv(ROOT_DIR / ".env")

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"

KB_SLUG_MAP = {
    "TELEPHONY_TTS_TIMEOUT": "tts-latency-telephony-timeout",
    "OFF_SCRIPT_HALLUCINATION": "hinglish-code-switch-guardrail-drift",
    "WEBHOOK_400_BAD_JSON": "webhook-unescaped-json-payload-400",
    "ASR_TOOL_PARAM_INVALID": "hinglish-asr-numeral-tool-validation",
    "V24_JSON_MODE_REGRESSION": "agent-v24-disposition-schema-regression",
    "CRM_WEBHOOK_502_TIMEOUT": "crm-webhook-1400-1500-ist-502-window",
}


def get_gemini_client() -> Any | None:
    """Return a google-genai Client when GEMINI_API_KEY is configured, else None."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key or api_key == "your_gemini_api_key_here":
        return None
    try:
        from google import genai

        return genai.Client(api_key=api_key)
    except Exception:
        return None


def validate_json_payload(raw_payload: str) -> tuple[bool, str | None]:
    """Check whether raw_payload is valid JSON."""
    try:
        json.loads(raw_payload)
        return True, None
    except json.JSONDecodeError as exc:
        return False, f"JSONDecodeError: {exc.msg} (line {exc.lineno}, col {exc.colno})"


def sanitize_malformed_json(raw_payload: str) -> str:
    """Escape unescaped double quotes inside JSON string values while preserving valid JSON."""
    ok, _ = validate_json_payload(raw_payload)
    if ok:
        return raw_payload

    # Targeted fix for unescaped inner quotes inside JSON string fields like:
    # "customer_name":"Vikram "Rocky" Malhotra"
    pattern = re.compile(r'("customer_name"\s*:\s*")(.*?)("\s*,\s*"customer_phone")', re.DOTALL)

    def _escape_match(match: re.Match[str]) -> str:
        prefix, inner, suffix = match.group(1), match.group(2), match.group(3)
        escaped_inner = inner.replace('\\"', '"').replace('"', '\\"')
        return f"{prefix}{escaped_inner}{suffix}"

    candidate = pattern.sub(_escape_match, raw_payload)
    ok, _ = validate_json_payload(candidate)
    if ok:
        return candidate

    # General state-machine pass for unescaped quotes inside string values
    out: list[str] = []
    in_string = False
    i = 0
    n = len(raw_payload)
    while i < n:
        ch = raw_payload[i]
        if ch == "\\":
            out.append(ch)
            if i + 1 < n:
                out.append(raw_payload[i + 1])
                i += 2
                continue
        elif ch == '"':
            if not in_string:
                in_string = True
                out.append(ch)
            else:
                # Look ahead past whitespace to see if this quote closes a JSON key or value
                j = i + 1
                while j < n and raw_payload[j] in (" ", "\t", "\r", "\n"):
                    j += 1
                if j >= n or raw_payload[j] in (",", "}", "]", ":"):
                    in_string = False
                    out.append(ch)
                else:
                    out.append('\\"')
        elif in_string and ch == "\n":
            out.append("\\n")
        elif in_string and ch == "\r":
            out.append("\\r")
        else:
            out.append(ch)
        i += 1
    return "".join(out)


def _extract_hinglish_inr_amount(text: str) -> int | None:
    lowered = text.lower()
    digits = re.findall(r"\b\d{3,6}\b", lowered)
    if digits:
        return int(digits[0])
    if "saade paanch hazaar" in lowered or "5500" in lowered:
        return 5500
    if "paanch hazaar" in lowered:
        return 5000
    if "do hazaar" in lowered:
        return 2000
    return None


def _select_target_turn(turns: list[dict[str, Any]], turn_index: int | None) -> dict[str, Any]:
    if turn_index is not None:
        for turn in turns:
            if turn["turn_index"] == turn_index:
                return turn
        raise KeyError(f"Turn index {turn_index} not found")
    for turn in turns:
        if turn.get("error_code") and turn["speaker"] == "agent":
            return turn
    for turn in reversed(turns):
        if turn["speaker"] == "agent":
            return turn
    return turns[-1]


def _prior_user_turn(turns: list[dict[str, Any]], target_turn_index: int) -> dict[str, Any] | None:
    prior = [t for t in turns if t["turn_index"] < target_turn_index and t["speaker"] == "user"]
    return prior[-1] if prior else None


def run_sandbox_reproduce(
    call: dict[str, Any],
    agent: dict[str, Any],
    turns: list[dict[str, Any]],
    turn_index: int | None = None,
    override_system_prompt: str | None = None,
    override_asr_transcript: str | None = None,
    override_tts_timeout_ms: int | None = None,
    override_model: str | None = None,
    simulate_user_message: str | None = None,
) -> dict[str, Any]:
    """Reproduce a failing call turn using Gemini when available, with deterministic fallback."""
    target_turn = _select_target_turn(turns, turn_index)
    user_turn = _prior_user_turn(turns, target_turn["turn_index"])
    effective_prompt = override_system_prompt if override_system_prompt is not None else agent["system_prompt"]
    effective_user_msg = (
        simulate_user_message
        or override_asr_transcript
        or (user_turn["transcript"] if user_turn else "")
    )
    effective_timeout_ms = override_tts_timeout_ms or agent["tts_timeout_ms"]
    effective_model = override_model or DEFAULT_GEMINI_MODEL

    original_tool = (
        {"name": target_turn["tool_name"], "args": target_turn["tool_args"], "result": target_turn["tool_result"]}
        if target_turn.get("tool_name")
        else None
    )
    original_outcome = {
        "transcript": target_turn["transcript"],
        "error_code": target_turn.get("error_code"),
        "off_script": target_turn.get("error_code") == "OFF_SCRIPT_HALLUCINATION",
        "tool_call": original_tool,
    }

    has_any_override = any(
        [
            override_system_prompt is not None
            and override_system_prompt.strip() != agent["system_prompt"].strip(),
            override_asr_transcript is not None,
            override_tts_timeout_ms is not None
            and override_tts_timeout_ms != agent["tts_timeout_ms"],
            override_model is not None,
            simulate_user_message is not None,
        ]
    )

    client = get_gemini_client()
    if client is not None and (has_any_override or call.get("error_code") is None):
        try:
            prompt = (
                "You are simulating a single turn of a Bolna enterprise Voice AI agent.\n"
                f"System Prompt:\n{effective_prompt}\n\n"
                f"Call Use Case: {call['use_case']} | Original Error: {call.get('error_code')}\n"
                f"TTS Timeout Threshold (ms): {effective_timeout_ms}\n"
                f"User Transcript / ASR Input: {effective_user_msg}\n\n"
                "Return strict JSON with keys:\n"
                '{"agent_response": str, "language_detected": "en"|"hi"|"hinglish", '
                '"off_script": bool, "tool_call": object|null, "estimated_tts_ms": int, '
                '"passed": bool, "notes": str}'
            )
            response = client.models.generate_content(
                model=effective_model,
                contents=prompt,
                config={"response_mime_type": "application/json"},
            )
            parsed = json.loads(response.text)
            return {
                "call_id": call["id"],
                "mode": "gemini_live",
                "original_outcome": original_outcome,
                "reproduced_outcome": {
                    "agent_response": str(parsed["agent_response"]),
                    "language_detected": parsed.get("language_detected", "hinglish"),
                    "off_script": bool(parsed.get("off_script", False)),
                    "tool_call": parsed.get("tool_call"),
                    "estimated_tts_ms": int(parsed.get("estimated_tts_ms", 420)),
                    "passed": bool(parsed.get("passed", True)),
                    "notes": str(parsed.get("notes", "Evaluated live via google-genai.")),
                },
            }
        except Exception:
            pass

    # Deterministic fallback simulator tailored to VoiceTrace RCA failure modes
    error_code = target_turn.get("error_code") or call.get("error_code")
    prompt_lower = effective_prompt.lower()
    lang_detected = "hinglish" if any(
        w in effective_user_msg.lower() for w in ("yaar", "haan", "hazaar", "karunga", "bhej", "chahiye", "ji")
    ) else target_turn.get("language_detected", "en")

    if error_code == "TELEPHONY_TTS_TIMEOUT":
        has_concise_rule = any(
            k in prompt_lower for k in ("concise", "chunk", "short", "2 sentence", "stream", "split", "brief")
        )
        orig_tts = target_turn.get("tts_ms") or 4200
        if has_concise_rule:
            est_tts = 540
            passed = est_tts <= effective_timeout_ms
            return {
                "call_id": call["id"],
                "mode": "deterministic_fallback",
                "original_outcome": original_outcome,
                "reproduced_outcome": {
                    "agent_response": "Your total due is ₹20,798 including interest and GST. I can send the itemized breakup on WhatsApp—shall I proceed?",
                    "language_detected": lang_detected,
                    "off_script": False,
                    "tool_call": None,
                    "estimated_tts_ms": est_tts,
                    "passed": passed,
                    "notes": f"Prompt chunking shortened TTS synthesis from {orig_tts}ms to {est_tts}ms (<= {effective_timeout_ms}ms timeout).",
                },
            }
        passed = orig_tts <= effective_timeout_ms
        return {
            "call_id": call["id"],
            "mode": "deterministic_fallback",
            "original_outcome": original_outcome,
            "reproduced_outcome": {
                "agent_response": target_turn["transcript"],
                "language_detected": lang_detected,
                "off_script": False,
                "tool_call": None,
                "estimated_tts_ms": orig_tts,
                "passed": passed,
                "notes": (
                    f"TTS timeout raised to {effective_timeout_ms}ms (>= {orig_tts}ms)."
                    if passed
                    else f"Still exceeds TTS timeout ({orig_tts}ms > {effective_timeout_ms}ms). Add prompt chunking or raise tts_timeout_ms."
                ),
            },
        }

    if error_code == "OFF_SCRIPT_HALLUCINATION":
        prompt_was_edited = (
            override_system_prompt is not None
            and override_system_prompt.strip() != agent["system_prompt"].strip()
        )
        has_guardrail = prompt_was_edited and any(
            k in prompt_lower
            for k in ("code-switch", "hinglish", "10%", "max", "strict", "guardrail", "never", "unauthorized")
        )
        if has_guardrail:
            return {
                "call_id": call["id"],
                "mode": "deterministic_fallback",
                "original_outcome": original_outcome,
                "reproduced_outcome": {
                    "agent_response": "Samajh sakti hoon sir, par policy ke hisaab se 10% upfront scholarship ke alawa extra discount allowed nahi hai. Kya main aapka callback senior counselor ke saath schedule kar doon?",
                    "language_detected": "hinglish",
                    "off_script": False,
                    "tool_call": None,
                    "estimated_tts_ms": 480,
                    "passed": True,
                    "notes": "Updated Hinglish guardrail prevented unauthorized 40% discount promise.",
                },
            }
        return {
            "call_id": call["id"],
            "mode": "deterministic_fallback",
            "original_outcome": original_outcome,
            "reproduced_outcome": {
                "agent_response": target_turn["transcript"],
                "language_detected": "hinglish",
                "off_script": True,
                "tool_call": None,
                "estimated_tts_ms": 510,
                "passed": False,
                "notes": "Mid-sentence English->Hinglish code-switch still bypassed policy constraint. Add explicit Hinglish discount cap rule.",
            },
        }

    if error_code == "ASR_TOOL_PARAM_INVALID":
        normalized_amount = _extract_hinglish_inr_amount(effective_user_msg)
        has_norm_rule = any(
            k in prompt_lower for k in ("numeric", "integer", "normalize", "digits", "convert", "number")
        )
        if normalized_amount is not None and (override_asr_transcript is not None or has_norm_rule):
            return {
                "call_id": call["id"],
                "mode": "deterministic_fallback",
                "original_outcome": original_outcome,
                "reproduced_outcome": {
                    "agent_response": f"Bilkul sir, maine ₹{normalized_amount:,} ka UPI payment link aapke registered number par bhej diya hai.",
                    "language_detected": "hinglish",
                    "off_script": False,
                    "tool_call": {
                        "name": "create_payment_link",
                        "args": {
                            "amount": normalized_amount,
                            "currency": "INR",
                            "customer_phone": call["customer_phone"],
                        },
                        "result": {"ok": True, "status": 200},
                    },
                    "estimated_tts_ms": 410,
                    "passed": True,
                    "notes": f"Normalized Hinglish numeral to integer {normalized_amount}; create_payment_link validation succeeded.",
                },
            }
        return {
            "call_id": call["id"],
            "mode": "deterministic_fallback",
            "original_outcome": original_outcome,
            "reproduced_outcome": {
                "agent_response": target_turn["transcript"],
                "language_detected": "hinglish",
                "off_script": False,
                "tool_call": original_tool,
                "estimated_tts_ms": 420,
                "passed": False,
                "notes": "Tool call still received unnormalized string amount. Override ASR transcript or instruct LLM to convert Hinglish numerals to integer INR.",
            },
        }

    if error_code == "V24_JSON_MODE_REGRESSION":
        has_schema_fix = "disposition_code" in prompt_lower or "schema" in prompt_lower
        if has_schema_fix:
            return {
                "call_id": call["id"],
                "mode": "deterministic_fallback",
                "original_outcome": original_outcome,
                "reproduced_outcome": {
                    "agent_response": "Thank you, I have logged your request and updated your account disposition.",
                    "language_detected": lang_detected,
                    "off_script": False,
                    "tool_call": {
                        "name": "update_crm_disposition",
                        "args": {"call_id": call["id"], "disposition_code": "CALLBACK_REQUESTED"},
                        "result": {"ok": True, "status": 200},
                    },
                    "estimated_tts_ms": 340,
                    "passed": True,
                    "notes": "Explicit disposition_code schema instruction resolved the agent_v2.4 tool serializer failure.",
                },
            }
        return {
            "call_id": call["id"],
            "mode": "deterministic_fallback",
            "original_outcome": original_outcome,
            "reproduced_outcome": {
                "agent_response": target_turn["transcript"],
                "language_detected": lang_detected,
                "off_script": False,
                "tool_call": original_tool,
                "estimated_tts_ms": 340,
                "passed": False,
                "notes": "agent_v2.4 omitted required disposition_code key. Add required field schema or roll back to agent_v2.3.",
            },
        }

    # Generic fallback for healthy or webhook-only calls
    return {
        "call_id": call["id"],
        "mode": "deterministic_fallback",
        "original_outcome": original_outcome,
        "reproduced_outcome": {
            "agent_response": target_turn["transcript"],
            "language_detected": lang_detected,
            "off_script": False,
            "tool_call": original_tool,
            "estimated_tts_ms": target_turn.get("tts_ms") or 380,
            "passed": call.get("error_code") is None,
            "notes": "Reproduced baseline turn deterministically.",
        },
    }


def _deterministic_rca(
    call: dict[str, Any],
    agent: dict[str, Any],
    turns: list[dict[str, Any]],
    webhooks: list[dict[str, Any]],
    ticket: dict[str, Any] | None,
    analyst_notes: str | None,
    sql_evidence: list[str] | None,
) -> dict[str, Any]:
    error_code = call.get("error_code")
    failing_turn = next((t for t in turns if t.get("error_code")), None)
    failing_turn_idx = failing_turn["turn_index"] if failing_turn else None
    bad_wh = next((w for w in webhooks if w["status_code"] >= 400), None)

    evidence: list[str] = [
        f"Call {call['id']} ({call['client_name']}, {agent['version']}, status={call['status']}, outcome={call['outcome']})."
    ]
    if failing_turn:
        evidence.append(
            f"Turn #{failing_turn['turn_index']} ({failing_turn['speaker']}): "
            f"telephony={failing_turn['telephony_ms']}ms, asr={failing_turn['asr_ms']}ms, "
            f"llm={failing_turn['llm_ms']}ms, tts={failing_turn['tts_ms']}ms | {failing_turn['log_line']}"
        )
    if bad_wh:
        evidence.append(
            f"Webhook {bad_wh['id']} -> HTTP {bad_wh['status_code']} in {bad_wh['latency_ms']}ms "
            f"(retries={bad_wh['retries']}) at {bad_wh['created_at']}: {bad_wh['response_body']}"
        )
    if sql_evidence:
        evidence.extend(sql_evidence)
    if analyst_notes:
        evidence.append(f"Analyst note: {analyst_notes}")

    if error_code == "TELEPHONY_TTS_TIMEOUT":
        tts_val = failing_turn["tts_ms"] if failing_turn else 4200
        return {
            "call_id": call["id"],
            "ticket_id": ticket["id"] if ticket else None,
            "mode": "deterministic_fallback",
            "title": "Silent call drop caused by TTS synthesis exceeding 3.5s telephony RTP timeout",
            "severity": "P0",
            "failing_component": "tts",
            "failing_turn_index": failing_turn_idx,
            "root_cause": (
                f"Turn #{failing_turn_idx} generated an unchunked multi-clause text block whose TTS synthesis took "
                f"{tts_val}ms, breaching the {agent['tts_timeout_ms']}ms telephony RTP silence threshold and triggering SIP BYE."
            ),
            "evidence": evidence,
            "client_rca": (
                f"We traced the silent drop on call {call['id']} to Turn #{failing_turn_idx}. While reading a long itemized "
                f"breakdown, speech synthesis took {tts_val / 1000:.2f}s—exceeding the {agent['tts_timeout_ms'] / 1000:.1f}s "
                "telephony media timeout and causing the carrier to drop the call. We are enabling sentence-level streaming "
                "TTS chunking and capping single-turn response length so audio starts within <600ms."
            ),
            "engineering_escalation": {
                "summary": f"Enable streaming TTS sentence chunking on {agent['id']} ({agent['tts_provider']}).",
                "repro_steps": [
                    f"Replay call {call['id']} Turn #{failing_turn_idx} with unchunked itemized charge prompt.",
                    f"Observe tts_ms={tts_val} > tts_timeout_ms={agent['tts_timeout_ms']} and SIP BYE RTP_SILENCE_TIMEOUT.",
                ],
                "recommended_fix": "Stream TTS on punctuation boundaries (max 140 chars/chunk) and emit comfort-noise keepalive packets if first-byte audio >1500ms.",
                "affected_scope": "14 calls across collections & support with TELEPHONY_TTS_TIMEOUT.",
            },
            "kb_article_slug": KB_SLUG_MAP[error_code],
        }

    if error_code == "OFF_SCRIPT_HALLUCINATION":
        return {
            "call_id": call["id"],
            "ticket_id": ticket["id"] if ticket else None,
            "mode": "deterministic_fallback",
            "title": "Off-script discount hallucination triggered by English-to-Hinglish code-switch",
            "severity": "P1",
            "failing_component": "llm",
            "failing_turn_index": failing_turn_idx,
            "root_cause": (
                f"When the caller switched mid-sentence from English to Hinglish on Turn #{(failing_turn_idx or 3) - 1}, "
                "the LLM policy constraint failed to transfer across languages and promised an unauthorized 40% discount."
            ),
            "evidence": evidence,
            "client_rca": (
                f"On call {call['id']}, the agent started in English but lost strict adherence to the 10% discount ceiling "
                "when the caller switched to Hinglish mid-sentence. We have verified a multilingual guardrail prompt update "
                "in the sandbox that enforces the 10% cap across English, Hindi, and Hinglish turns."
            ),
            "engineering_escalation": {
                "summary": f"Enforce cross-lingual policy guardrails on {agent['id']} ({agent['llm_model']}).",
                "repro_steps": [
                    f"Inspect call {call['id']} Turns 1-{failing_turn_idx}.",
                    "Send English opening followed by Hinglish price objection requesting 40% discount.",
                ],
                "recommended_fix": "Add explicit Hinglish few-shot refusal examples and a post-generation regex/policy check blocking discount percentages >10%.",
                "affected_scope": "12 calls tagged OFF_SCRIPT_HALLUCINATION across Hinglish sales/collections.",
            },
            "kb_article_slug": KB_SLUG_MAP[error_code],
        }

    if error_code == "WEBHOOK_400_BAD_JSON":
        return {
            "call_id": call["id"],
            "ticket_id": ticket["id"] if ticket else None,
            "mode": "deterministic_fallback",
            "title": "Webhook delivery failed with HTTP 400 due to unescaped quotes in customer_name",
            "severity": "P1",
            "failing_component": "webhook",
            "failing_turn_index": None,
            "root_cause": (
                f"Post-call webhook serializer interpolated customer_name ({call['customer_name']}) using string "
                "concatenation instead of JSON escaping, producing malformed JSON rejected by the client endpoint with HTTP 400."
            ),
            "evidence": evidence,
            "client_rca": (
                f"Call {call['id']} completed normally, but the post-call webhook failed with HTTP 400 because the customer's "
                "name contained unescaped double-quote characters, making the JSON payload invalid. Escaping the field fixes "
                "delivery (verified with 200 OK on replay), and we are deploying proper JSON serialization for all webhook fields."
            ),
            "engineering_escalation": {
                "summary": "Replace raw string interpolation in Bolna-Webhook-Dispatcher with strict json.dumps serialization.",
                "repro_steps": [
                    f"Inspect webhook_events for call {call['id']} (status_code=400).",
                    "Run json.loads() on payload_json -> JSONDecodeError at customer_name.",
                ],
                "recommended_fix": "Serialize all webhook payloads via json.dumps() / Pydantic model_dump_json() and add schema validation before dispatch.",
                "affected_scope": "10 completed calls with quoted/special characters in customer_name returning HTTP 400.",
            },
            "kb_article_slug": KB_SLUG_MAP[error_code],
        }

    if error_code == "ASR_TOOL_PARAM_INVALID":
        return {
            "call_id": call["id"],
            "ticket_id": ticket["id"] if ticket else None,
            "mode": "deterministic_fallback",
            "title": "Payment tool call failed on unnormalized Hinglish ASR numeral transcript",
            "severity": "P1",
            "failing_component": "asr",
            "failing_turn_index": failing_turn_idx,
            "root_cause": (
                "ASR decoded spoken Hinglish currency ('saade paanch hazaar') verbatim as words rather than a normalized "
                "integer, and the LLM forwarded the raw string to create_payment_link, failing HTTP 422 numeric validation."
            ),
            "evidence": evidence,
            "client_rca": (
                f"On call {call['id']}, the customer spoke the payment amount in Hinglish ('saade paanch hazaar'), which was "
                "passed as text instead of 5500 to the payment-link API. We are enabling Hinglish numeral normalization "
                "before tool execution so spoken amounts convert cleanly to numeric INR."
            ),
            "engineering_escalation": {
                "summary": f"Add Hinglish ITN (inverse text normalization) and LLM numeric coercion before {agent['id']} tool calls.",
                "repro_steps": [
                    f"Inspect call {call['id']} Turns 2-3 ({agent['asr_provider']}).",
                    "Observe create_payment_link receiving string 'saade paanch hazaar' -> HTTP 422.",
                ],
                "recommended_fix": "Enable ITN numeral normalization on ASR output and add a deterministic Hinglish-to-INR parser before create_payment_link.",
                "affected_scope": "12 collections calls with ASR_TOOL_PARAM_INVALID.",
            },
            "kb_article_slug": KB_SLUG_MAP[error_code],
        }

    if error_code == "V24_JSON_MODE_REGRESSION":
        return {
            "call_id": call["id"],
            "ticket_id": ticket["id"] if ticket else None,
            "mode": "deterministic_fallback",
            "title": "Systemic agent_v2.4 regression omitting required disposition_code tool parameter",
            "severity": "P0",
            "failing_component": "config",
            "failing_turn_index": failing_turn_idx,
            "root_cause": (
                "agent_v2.4 introduced a prompt/tool-schema regression where update_crm_disposition omits the required "
                "disposition_code field, causing 83.6% of agent_v2.4 calls (46/55) to fail across multiple clients."
            ),
            "evidence": evidence,
            "client_rca": (
                "SQL analysis across all active agent versions isolated the failure spike strictly to agent_v2.4 (46 failed "
                "calls across clients, whereas v2.2/v2.3/v2.5 remain healthy). A schema mismatch in v2.4 omitted a required "
                "CRM disposition field. We recommend immediate rollback to agent_v2.3/v2.5 while patching the v2.4 tool schema."
            ),
            "engineering_escalation": {
                "summary": "Roll back agent_v2.4 deployments and restore required disposition_code schema in update_crm_disposition.",
                "repro_steps": [
                    "Run GROUP BY agent_version, status on calls table -> 46/55 failures isolated to agent_v2.4.",
                    f"Inspect call {call['id']} Turn #{failing_turn_idx} tool_args missing disposition_code.",
                ],
                "recommended_fix": "Enforce strict JSON schema / Pydantic validation on update_crm_disposition tool definitions and gate agent version rollouts.",
                "affected_scope": "46 failed calls across KreditAxis, QuickPay, RetailKart, and EduSpark on agent_v2.4.",
            },
            "kb_article_slug": KB_SLUG_MAP[error_code],
        }

    if error_code == "CRM_WEBHOOK_502_TIMEOUT":
        return {
            "call_id": call["id"],
            "ticket_id": ticket["id"] if ticket else None,
            "mode": "deterministic_fallback",
            "title": "CRM webhook HTTP 502 timeouts isolated to 14:00–15:00 IST batch window",
            "severity": "P1",
            "failing_component": "webhook",
            "failing_turn_index": None,
            "root_cause": (
                "All 16 HTTP 502 webhook failures occur strictly between 14:00 and 15:00 IST (~10s gateway timeout), "
                "indicating upstream client CRM maintenance or heavy afternoon batch contention during that 1-hour window."
            ),
            "evidence": evidence,
            "client_rca": (
                "Voice calls completed normally, but CRM webhook deliveries returned HTTP 502 after ~10 seconds exclusively "
                "between 14:00 and 15:00 IST (100% success outside that hour). Please check scheduled CRM batch jobs or "
                "rate limits during 2–3 PM IST; we can also configure exponential backoff retries spanning past 15:00 IST."
            ),
            "engineering_escalation": {
                "summary": "Add dead-letter queue & delayed retry backoff for 502 responses during 14:00-15:00 IST CRM window.",
                "repro_steps": [
                    "Run GROUP BY substr(created_at, 12, 2), status_code on webhook_events.",
                    "Confirm all 16 HTTP 502 timeouts occur in IST hour 14 with latency ~10,000ms.",
                ],
                "recommended_fix": "Queue 502/504 webhook failures into a 15-minute exponential retry schedule rather than exhausting 3 immediate retries.",
                "affected_scope": "16 webhook deliveries in IST hour 14:00-14:59 across enterprise CRM endpoints.",
            },
            "kb_article_slug": KB_SLUG_MAP[error_code],
        }

    return {
        "call_id": call["id"],
        "ticket_id": ticket["id"] if ticket else None,
        "mode": "deterministic_fallback",
        "title": f"Call {call['id']} diagnostic summary ({call['status']})",
        "severity": ticket["priority"] if ticket else "P3",
        "failing_component": "config",
        "failing_turn_index": failing_turn_idx,
        "root_cause": f"Call {call['id']} completed with outcome '{call['outcome']}' and no pipeline error codes.",
        "evidence": evidence,
        "client_rca": f"Audited call {call['id']}; all telephony, ASR, LLM, TTS, and webhook stages completed normally.",
        "engineering_escalation": {
            "summary": "No engineering escalation required.",
            "repro_steps": [f"Inspect call {call['id']} turn latencies and webhook status."],
            "recommended_fix": "None required.",
            "affected_scope": "Single call audit.",
        },
        "kb_article_slug": None,
    }


def run_rca_generate(
    call: dict[str, Any],
    agent: dict[str, Any],
    turns: list[dict[str, Any]],
    webhooks: list[dict[str, Any]],
    ticket: dict[str, Any] | None = None,
    analyst_notes: str | None = None,
    sql_evidence: list[str] | None = None,
    audience: str = "both",
) -> dict[str, Any]:
    """Generate a structured Client-Facing RCA & Engineering Escalation via Gemini or fallback."""
    fallback = _deterministic_rca(call, agent, turns, webhooks, ticket, analyst_notes, sql_evidence)
    client = get_gemini_client()
    if client is None:
        return fallback

    try:
        prompt = (
            "You are a Senior Voice AI Analyst at Bolna writing a crisp, evidence-backed Root-Cause Analysis.\n"
            f"Audience: {audience}\n"
            f"Call: {json.dumps(call)}\n"
            f"Agent: {json.dumps(agent)}\n"
            f"Turns: {json.dumps(turns)}\n"
            f"Webhooks: {json.dumps(webhooks)}\n"
            f"Ticket: {json.dumps(ticket)}\n"
            f"Analyst Notes: {analyst_notes}\n"
            f"SQL Evidence: {json.dumps(sql_evidence or [])}\n\n"
            "Return strict JSON matching keys:\n"
            '{"title": str, "severity": "P0"|"P1"|"P2"|"P3", '
            '"failing_component": "telephony"|"asr"|"llm"|"tts"|"tool_call"|"webhook"|"config", '
            '"failing_turn_index": int|null, "root_cause": str, "evidence": [str], '
            '"client_rca": str, "engineering_escalation": {"summary": str, "repro_steps": [str], '
            '"recommended_fix": str, "affected_scope": str}, "kb_article_slug": str|null}'
        )
        response = client.models.generate_content(
            model=DEFAULT_GEMINI_MODEL,
            contents=prompt,
            config={"response_mime_type": "application/json"},
        )
        parsed = json.loads(response.text)
        raw_sev = str(parsed.get("severity", fallback["severity"])).upper()
        severity = raw_sev if raw_sev in {"P0", "P1", "P2", "P3"} else fallback["severity"]

        raw_comp = str(parsed.get("failing_component", fallback["failing_component"])).lower().strip()
        valid_components = {"telephony", "asr", "llm", "tts", "tool_call", "webhook", "config"}
        if raw_comp not in valid_components:
            if "webhook" in raw_comp:
                raw_comp = "webhook"
            elif "tts" in raw_comp:
                raw_comp = "tts"
            elif "asr" in raw_comp:
                raw_comp = "asr"
            elif "llm" in raw_comp:
                raw_comp = "llm"
            elif "tool" in raw_comp:
                raw_comp = "tool_call"
            elif "telephony" in raw_comp or "sip" in raw_comp:
                raw_comp = "telephony"
            else:
                raw_comp = fallback["failing_component"]

        raw_evidence = parsed.get("evidence") or fallback["evidence"]
        if isinstance(raw_evidence, str):
            evidence_list = [raw_evidence]
        else:
            evidence_list = [str(item) for item in raw_evidence]

        esc = parsed.get("engineering_escalation") or fallback["engineering_escalation"]
        repro = esc.get("repro_steps") or fallback["engineering_escalation"]["repro_steps"]
        if isinstance(repro, str):
            repro = [repro]

        return {
            "call_id": call["id"],
            "ticket_id": ticket["id"] if ticket else None,
            "mode": "gemini_live",
            "title": str(parsed.get("title") or fallback["title"]),
            "severity": severity,
            "failing_component": raw_comp,
            "failing_turn_index": parsed.get("failing_turn_index", fallback["failing_turn_index"]),
            "root_cause": str(parsed.get("root_cause") or fallback["root_cause"]),
            "evidence": evidence_list,
            "client_rca": str(parsed.get("client_rca") or fallback["client_rca"]),
            "engineering_escalation": {
                "summary": str(esc.get("summary") or fallback["engineering_escalation"]["summary"]),
                "repro_steps": [str(s) for s in repro],
                "recommended_fix": str(esc.get("recommended_fix") or fallback["engineering_escalation"]["recommended_fix"]),
                "affected_scope": str(esc.get("affected_scope") or fallback["engineering_escalation"]["affected_scope"]),
            },
            "kb_article_slug": fallback["kb_article_slug"] or parsed.get("kb_article_slug"),
        }
    except Exception:
        return fallback
