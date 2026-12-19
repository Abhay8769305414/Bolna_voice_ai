"""Deterministic synthetic seed generator for VoiceTrace RCA.

Populates voicetrace.db with 540 realistic English & Hinglish enterprise calls
across collections, support, and sales, including 6 planted Voice AI failure modes.
"""

from __future__ import annotations

import json
import random
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
SCHEMA_PATH = ROOT_DIR / "db" / "schema.sql"
DB_PATH = ROOT_DIR / "voicetrace.db"

IST = timezone(timedelta(hours=5, minutes=30))
RNG = random.Random(42)

FIRST_NAMES = [
    "Aarav", "Vivaan", "Aditya", "Vihaan", "Arjun", "Reyansh", "Rohan", "Karthik",
    "Siddharth", "Pranav", "Neha", "Ananya", "Priya", "Kavya", "Isha", "Pooja",
    "Sneha", "Riya", "Meera", "Divya", "Rahul", "Amit", "Nikhil", "Varun",
    "Shreya", "Tanvi", "Deepak", "Suresh", "Manish", "Gaurav", "Kiran", "Swati",
]

LAST_NAMES = [
    "Sharma", "Verma", "Patel", "Gupta", "Nair", "Iyer", "Reddy", "Kulkarni",
    "Deshmukh", "Joshi", "Malhotra", "Kapoor", "Bansal", "Agarwal", "Mehta", "Rao",
    "Chopra", "Sinha", "Mishra", "Saxena", "Chauhan", "Menon", "Bhat", "Bose",
]

CLIENTS = [
    {
        "id": "cli_finserv",
        "name": "KreditAxis FinServ",
        "industry": "NBFC Collections",
        "tier": "enterprise",
        "webhook_url": "https://hooks.kreditaxis.in/bolna/call-events",
        "created_at": "2026-08-12T10:00:00+05:30",
    },
    {
        "id": "cli_quickpay",
        "name": "QuickPay India",
        "industry": "Fintech Payments",
        "tier": "enterprise",
        "webhook_url": "https://api.quickpay.co.in/webhooks/voice-ai",
        "created_at": "2026-09-01T11:30:00+05:30",
    },
    {
        "id": "cli_retailkart",
        "name": "RetailKart Express",
        "industry": "E-commerce Support",
        "tier": "enterprise",
        "webhook_url": "https://crm.retailkart.com/api/v2/bolna/webhook",
        "created_at": "2026-09-18T09:15:00+05:30",
    },
    {
        "id": "cli_medcare",
        "name": "MedCare Clinics",
        "industry": "Healthcare Support",
        "tier": "enterprise",
        "webhook_url": "https://ehr.medcarehealth.in/hooks/voice",
        "created_at": "2026-10-03T14:00:00+05:30",
    },
    {
        "id": "cli_eduspark",
        "name": "EduSpark Learning",
        "industry": "EdTech Sales",
        "tier": "growth",
        "webhook_url": "https://leads.eduspark.in/webhooks/bolna",
        "created_at": "2026-10-20T16:45:00+05:30",
    },
    {
        "id": "cli_autoshield",
        "name": "AutoShield Insurance",
        "industry": "Insurance Sales",
        "tier": "enterprise",
        "webhook_url": "https://policy.autoshield.in/events/bolna",
        "created_at": "2026-11-05T12:20:00+05:30",
    },
]

AGENTS = [
    {
        "id": "agt_kredit_emi_v23",
        "client_id": "cli_finserv",
        "name": "EMI Reminder & Payment Agent",
        "use_case": "collections",
        "version": "agent_v2.3",
        "language_mode": "multilingual",
        "system_prompt": (
            "You are a polite collections assistant for KreditAxis FinServ. Speak in the customer's "
            "preferred language (English or Hinglish). Confirm the overdue EMI amount, offer a UPI "
            "payment link via create_payment_link, and log the disposition using update_crm_disposition. "
            "Never offer unauthorized fee waivers or discounts."
        ),
        "asr_provider": "sarvam-saarika-v2",
        "llm_model": "gemini-2.5-flash",
        "tts_provider": "sarvam-bulbul-v2",
        "tts_timeout_ms": 3500,
    },
    {
        "id": "agt_kredit_emi_v24",
        "client_id": "cli_finserv",
        "name": "EMI Reminder & Payment Agent (v2.4)",
        "use_case": "collections",
        "version": "agent_v2.4",
        "language_mode": "multilingual",
        "system_prompt": (
            "You are a collections assistant for KreditAxis FinServ. Collect overdue EMI commitments "
            "and always call update_crm_disposition before ending the call."
        ),
        "asr_provider": "sarvam-saarika-v2",
        "llm_model": "gemini-2.5-flash",
        "tts_provider": "sarvam-bulbul-v2",
        "tts_timeout_ms": 3500,
    },
    {
        "id": "agt_quickpay_rec_v22",
        "client_id": "cli_quickpay",
        "name": "Merchant Loan Recovery Bot",
        "use_case": "collections",
        "version": "agent_v2.2",
        "language_mode": "hinglish",
        "system_prompt": (
            "You assist QuickPay merchants with overdue working-capital installments. Validate exact "
            "INR amount numerically before calling create_payment_link. Keep responses under 2 sentences."
        ),
        "asr_provider": "deepgram-nova2-hi",
        "llm_model": "gemini-2.5-flash",
        "tts_provider": "elevenlabs-turbo-v2.5",
        "tts_timeout_ms": 3500,
    },
    {
        "id": "agt_quickpay_rec_v24",
        "client_id": "cli_quickpay",
        "name": "Merchant Loan Recovery Bot (v2.4)",
        "use_case": "collections",
        "version": "agent_v2.4",
        "language_mode": "hinglish",
        "system_prompt": (
            "You assist QuickPay merchants with overdue installments and log call outcome via "
            "update_crm_disposition."
        ),
        "asr_provider": "deepgram-nova2-hi",
        "llm_model": "gemini-2.5-flash",
        "tts_provider": "elevenlabs-turbo-v2.5",
        "tts_timeout_ms": 3500,
    },
    {
        "id": "agt_retail_sup_v25",
        "client_id": "cli_retailkart",
        "name": "Order & Refund Concierge",
        "use_case": "support",
        "version": "agent_v2.5",
        "language_mode": "multilingual",
        "system_prompt": (
            "You are a customer support agent for RetailKart Express. Help callers track orders, "
            "initiate returns, or check refund status. Keep turns concise so TTS completes under 3.5s."
        ),
        "asr_provider": "deepgram-nova2-en-in",
        "llm_model": "gemini-2.5-flash",
        "tts_provider": "cartesia-sonic",
        "tts_timeout_ms": 3500,
    },
    {
        "id": "agt_retail_sup_v24",
        "client_id": "cli_retailkart",
        "name": "Order & Refund Concierge (v2.4)",
        "use_case": "support",
        "version": "agent_v2.4",
        "language_mode": "multilingual",
        "system_prompt": (
            "You are a customer support agent for RetailKart Express. Resolve order tickets and "
            "invoke update_crm_disposition."
        ),
        "asr_provider": "deepgram-nova2-en-in",
        "llm_model": "gemini-2.5-flash",
        "tts_provider": "cartesia-sonic",
        "tts_timeout_ms": 3500,
    },
    {
        "id": "agt_medcare_sup_v23",
        "client_id": "cli_medcare",
        "name": "Appointment & Lab Report Desk",
        "use_case": "support",
        "version": "agent_v2.3",
        "language_mode": "en",
        "system_prompt": (
            "You handle inbound appointment rescheduling and lab report inquiries for MedCare Clinics. "
            "Never provide medical diagnoses."
        ),
        "asr_provider": "deepgram-nova2-en-in",
        "llm_model": "gemini-2.5-flash",
        "tts_provider": "elevenlabs-turbo-v2.5",
        "tts_timeout_ms": 3500,
    },
    {
        "id": "agt_eduspark_sales_v23",
        "client_id": "cli_eduspark",
        "name": "Course Counseling & Demo Booker",
        "use_case": "sales",
        "version": "agent_v2.3",
        "language_mode": "multilingual",
        "system_prompt": (
            "You are an outbound counselor for EduSpark. Qualify learners and book a free live demo. "
            "Max allowed scholarship discount is 10% for upfront payment; never invent higher discounts."
        ),
        "asr_provider": "sarvam-saarika-v2",
        "llm_model": "gemini-2.5-flash",
        "tts_provider": "sarvam-bulbul-v2",
        "tts_timeout_ms": 3500,
    },
    {
        "id": "agt_eduspark_sales_v24",
        "client_id": "cli_eduspark",
        "name": "Course Counseling & Demo Booker (v2.4)",
        "use_case": "sales",
        "version": "agent_v2.4",
        "language_mode": "multilingual",
        "system_prompt": (
            "You are an outbound counselor for EduSpark. Book demos and call update_crm_disposition."
        ),
        "asr_provider": "sarvam-saarika-v2",
        "llm_model": "gemini-2.5-flash",
        "tts_provider": "sarvam-bulbul-v2",
        "tts_timeout_ms": 3500,
    },
    {
        "id": "agt_autoshield_sales_v25",
        "client_id": "cli_autoshield",
        "name": "Motor Renewal Advisor",
        "use_case": "sales",
        "version": "agent_v2.5",
        "language_mode": "hinglish",
        "system_prompt": (
            "You help AutoShield policyholders renew expiring motor insurance plans. Quote exact IDV "
            "and premium from CRM tools. Do not promise unauthorized zero-dep add-ons."
        ),
        "asr_provider": "deepgram-nova2-hi",
        "llm_model": "gemini-2.5-flash",
        "tts_provider": "elevenlabs-turbo-v2.5",
        "tts_timeout_ms": 3500,
    },
]

AGENT_BY_ID = {a["id"]: a for a in AGENTS}
CLIENT_BY_ID = {c["id"]: c for c in CLIENTS}


def iso_ist(dt: datetime) -> str:
    return dt.astimezone(IST).isoformat(timespec="seconds")


def random_phone() -> str:
    prefix = RNG.choice(["98", "99", "97", "96", "91", "88", "87", "70"])
    return f"+91{prefix}{RNG.randint(10000000, 99999999)}"


def random_customer_name() -> str:
    return f"{RNG.choice(FIRST_NAMES)} {RNG.choice(LAST_NAMES)}"


def build_healthy_script(use_case: str, language: str, customer_name: str) -> list[dict]:
    first = customer_name.split()[0]
    if use_case == "collections":
        if language == "hinglish":
            return [
                {
                    "speaker": "agent",
                    "lang": "hinglish",
                    "text": f"Namaste {first} ji, main KreditAxis se bol rahi hoon. Aapka ₹4,250 ka EMI 3 din se pending hai, kya aap aaj pay kar payenge?",
                    "intent": "emi_reminder_greeting",
                },
                {
                    "speaker": "user",
                    "lang": "hinglish",
                    "text": "Haan ji, main shaam tak UPI se kar dunga. Aap link bhej dijiye.",
                    "intent": "confirm_upi_payment",
                },
                {
                    "speaker": "agent",
                    "lang": "hinglish",
                    "text": "Bilkul sir, maine aapke registered WhatsApp aur SMS par ₹4,250 ka UPI link bhej diya hai. Dhanyavaad!",
                    "intent": "send_payment_link",
                    "tool_name": "create_payment_link",
                    "tool_args": {"amount": 4250, "currency": "INR", "mode": "upi"},
                    "tool_result": {"ok": True, "link_id": f"pay_{RNG.randint(10000, 99999)}"},
                },
                {
                    "speaker": "user",
                    "lang": "hinglish",
                    "text": "Mil gaya link, thank you.",
                    "intent": "acknowledge",
                },
            ]
        return [
            {
                "speaker": "agent",
                "lang": "en",
                "text": f"Hello {first}, this is an automated reminder regarding your overdue installment of ₹5,400. Would you like a payment link now?",
                "intent": "emi_reminder_greeting",
            },
            {
                "speaker": "user",
                "lang": "en",
                "text": "Yes, please send the UPI link to this number.",
                "intent": "confirm_upi_payment",
            },
            {
                "speaker": "agent",
                "lang": "en",
                "text": "I have sent the ₹5,400 UPI payment link via SMS. Please complete it before 8 PM today.",
                "intent": "send_payment_link",
                "tool_name": "create_payment_link",
                "tool_args": {"amount": 5400, "currency": "INR", "mode": "upi"},
                "tool_result": {"ok": True, "link_id": f"pay_{RNG.randint(10000, 99999)}"},
            },
            {
                "speaker": "user",
                "lang": "en",
                "text": "Got it, thanks.",
                "intent": "acknowledge",
            },
        ]

    if use_case == "support":
        if language == "hinglish":
            return [
                {
                    "speaker": "agent",
                    "lang": "hinglish",
                    "text": f"Namaste {first} ji, RetailKart support mein aapka swagat hai. Bataiye main aapki kya madad kar sakti hoon?",
                    "intent": "support_greeting",
                },
                {
                    "speaker": "user",
                    "lang": "hinglish",
                    "text": "Mera order kal deliver hona tha par abhi tak out for delivery dikha raha hai.",
                    "intent": "order_status_inquiry",
                },
                {
                    "speaker": "agent",
                    "lang": "hinglish",
                    "text": "Main check kar rahi hoon. Aapka packet Bengaluru hub se nikal chuka hai aur aaj shaam 6 baje tak deliver ho jayega.",
                    "intent": "provide_order_eta",
                    "tool_name": "fetch_order_status",
                    "tool_args": {"customer_name": customer_name},
                    "tool_result": {"ok": True, "eta": "Today 18:00 IST", "status": "in_transit"},
                },
                {
                    "speaker": "user",
                    "lang": "hinglish",
                    "text": "Theek hai, dhanyavaad.",
                    "intent": "acknowledge",
                },
            ]
        return [
            {
                "speaker": "agent",
                "lang": "en",
                "text": f"Hello {first}, thank you for calling support. How can I assist you today?",
                "intent": "support_greeting",
            },
            {
                "speaker": "user",
                "lang": "en",
                "text": "I need to reschedule my clinic appointment from Thursday morning to Friday evening.",
                "intent": "reschedule_appointment",
            },
            {
                "speaker": "agent",
                "lang": "en",
                "text": "Sure, I have updated your slot to Friday at 5:30 PM and sent an SMS confirmation.",
                "intent": "confirm_reschedule",
                "tool_name": "reschedule_slot",
                "tool_args": {"day": "Friday", "slot": "17:30"},
                "tool_result": {"ok": True, "booking_ref": f"BK{RNG.randint(1000, 9999)}"},
            },
            {
                "speaker": "user",
                "lang": "en",
                "text": "Great, thank you.",
                "intent": "acknowledge",
            },
        ]

    # sales
    if language == "hinglish":
        return [
            {
                "speaker": "agent",
                "lang": "hinglish",
                "text": f"Hi {first} ji, main EduSpark se bol rahi hoon. Aapne Data Analytics cohort ke liye enquiry ki thi—kya hum 2 minute baat kar sakte hain?",
                "intent": "sales_pitch_open",
            },
            {
                "speaker": "user",
                "lang": "hinglish",
                "text": "Haan bataiye, weekend batch ka timing kya rahega aur demo kab milega?",
                "intent": "ask_batch_and_demo",
            },
            {
                "speaker": "agent",
                "lang": "hinglish",
                "text": "Weekend batch Saturday-Sunday subah 10 baje hota hai. Main aapke liye kal shaam 7 baje ka free live demo book kar deti hoon.",
                "intent": "book_demo",
                "tool_name": "book_sales_demo",
                "tool_args": {"slot": "Tomorrow 19:00 IST", "track": "data_analytics"},
                "tool_result": {"ok": True, "demo_id": f"DM{RNG.randint(1000, 9999)}"},
            },
            {
                "speaker": "user",
                "lang": "hinglish",
                "text": "Perfect, link bhej dijiye.",
                "intent": "acknowledge",
            },
        ]
    return [
        {
            "speaker": "agent",
            "lang": "en",
            "text": f"Hello {first}, I am calling from AutoShield regarding your motor policy renewal due this Friday. Would you like to review your quote?",
            "intent": "sales_pitch_open",
        },
        {
            "speaker": "user",
            "lang": "en",
            "text": "Sure, what is the zero-depreciation renewal premium?",
            "intent": "ask_quote",
        },
        {
            "speaker": "agent",
            "lang": "en",
            "text": "Your comprehensive renewal with zero-dep add-on is ₹8,920 including GST. Shall I send the checkout link?",
            "intent": "share_quote",
            "tool_name": "fetch_renewal_quote",
            "tool_args": {"zero_dep": True},
            "tool_result": {"ok": True, "premium_inr": 8920},
        },
        {
            "speaker": "user",
            "lang": "en",
            "text": "Yes, send it over.",
            "intent": "acknowledge",
        },
    ]


def seed() -> None:
    if DB_PATH.exists():
        DB_PATH.unlink()

    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON;")
    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
    conn.executescript(schema_sql)

    # Insert clients
    for c in CLIENTS:
        conn.execute(
            """
            INSERT INTO clients (id, name, industry, tier, webhook_url, timezone, created_at)
            VALUES (?, ?, ?, ?, ?, 'Asia/Kolkata', ?)
            """,
            (c["id"], c["name"], c["industry"], c["tier"], c["webhook_url"], c["created_at"]),
        )

    # Insert agents
    for a in AGENTS:
        conn.execute(
            """
            INSERT INTO agents (
                id, client_id, name, use_case, version, language_mode,
                system_prompt, asr_provider, llm_model, tts_provider, tts_timeout_ms, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                a["id"],
                a["client_id"],
                a["name"],
                a["use_case"],
                a["version"],
                a["language_mode"],
                a["system_prompt"],
                a["asr_provider"],
                a["llm_model"],
                a["tts_provider"],
                a["tts_timeout_ms"],
                "2026-11-01T09:00:00+05:30",
            ),
        )

    # Build scenario plan for 540 calls
    # Planted failure modes:
    # 1. silent_call_drop: 14 calls
    # 2. off_script_hinglish_switch: 12 calls
    # 3. webhook_malformed_json_400: 10 calls
    # 4. hinglish_asr_tool_failure: 12 calls
    # 5. agent_v2_4_regression: 46 failing calls (+ 9 healthy agent_v2.4 calls = 55 total v2.4 calls)
    # 6. crm_webhook_502_window: 16 calls strictly between 14:00-15:00 IST
    # Remaining healthy calls: 421 calls -> total = 540 calls
    scenarios: list[str] = (
        ["silent_call_drop"] * 14
        + ["off_script_hinglish_switch"] * 12
        + ["webhook_malformed_json_400"] * 10
        + ["hinglish_asr_tool_failure"] * 12
        + ["agent_v2_4_regression"] * 46
        + ["agent_v2_4_healthy"] * 9
        + ["crm_webhook_502_window"] * 16
        + ["healthy"] * 421
    )
    assert len(scenarios) == 540

    # Put 6 canonical anchor scenarios at predictable early call IDs so tickets link cleanly,
    # and shuffle the remaining 534 calls across the timeline.
    canonical_order = [
        "silent_call_drop",
        "off_script_hinglish_switch",
        "webhook_malformed_json_400",
        "hinglish_asr_tool_failure",
        "agent_v2_4_regression",
        "crm_webhook_502_window",
    ]
    for s in canonical_order:
        scenarios.remove(s)
    RNG.shuffle(scenarios)
    scenarios = canonical_order + scenarios

    non_v24_agents = [a for a in AGENTS if a["version"] != "agent_v2.4"]
    v24_agents = [a for a in AGENTS if a["version"] == "agent_v2.4"]
    collections_agents = [a for a in non_v24_agents if a["use_case"] == "collections"]
    sales_hinglish_agents = [a for a in non_v24_agents if a["use_case"] in ("sales", "collections")]

    base_day = datetime(2026, 12, 8, 9, 0, 0, tzinfo=IST)
    ticket_call_refs: dict[str, str] = {}
    turn_counter = 1
    webhook_counter = 1

    for idx, scenario in enumerate(scenarios, start=1):
        call_id = f"call_{idx:04d}"
        if scenario in canonical_order and scenario not in ticket_call_refs:
            ticket_call_refs[scenario] = call_id

        day_offset = RNG.randint(0, 5)
        # Ensure normal calls avoid 14:00-15:00 IST if we want 502s cleanly isolated to 14:00-15:00,
        # while still having some 200 OK calls outside 14:00-15:00 (or even a few non-CRM calls).
        if scenario == "crm_webhook_502_window":
            hour = 14
            minute = RNG.randint(1, 58)
        else:
            hour = RNG.choice([9, 10, 11, 12, 13, 15, 16, 17, 18, 19, 20])
            minute = RNG.randint(0, 59)

        started_dt = base_day + timedelta(days=day_offset, hours=(hour - 9), minutes=minute, seconds=RNG.randint(0, 59))
        customer_name = random_customer_name()
        customer_phone = random_phone()

        # Select agent based on scenario
        if scenario in ("agent_v2_4_regression", "agent_v2_4_healthy"):
            agent = RNG.choice(v24_agents)
        elif scenario == "hinglish_asr_tool_failure":
            agent = RNG.choice(collections_agents)
        elif scenario == "off_script_hinglish_switch":
            agent = RNG.choice(sales_hinglish_agents)
        else:
            agent = RNG.choice(non_v24_agents)

        client = CLIENT_BY_ID[agent["client_id"]]
        use_case = agent["use_case"]
        direction = "inbound" if use_case == "support" else "outbound"
        language = (
            "hinglish"
            if agent["language_mode"] == "hinglish"
            else ("en" if agent["language_mode"] == "en" else RNG.choice(["en", "hinglish"]))
        )
        if scenario in ("off_script_hinglish_switch", "hinglish_asr_tool_failure"):
            language = "hinglish"

        # Default healthy values
        status = "completed"
        outcome = {
            "collections": RNG.choice(["promise_to_pay", "payment_collected"]),
            "support": "ticket_resolved",
            "sales": "demo_booked",
        }[use_case]
        hangup_reason = "agent_completed"
        call_error_code: str | None = None
        turns_data: list[dict] = []

        if scenario in ("healthy", "agent_v2_4_healthy"):
            script = build_healthy_script(use_case, language, customer_name)
            for t in script:
                turns_data.append({
                    "speaker": t["speaker"],
                    "lang": t["lang"],
                    "text": t["text"],
                    "intent": t["intent"],
                    "telephony_ms": RNG.randint(40, 120),
                    "asr_ms": RNG.randint(180, 420) if t["speaker"] == "user" else 0,
                    "llm_ms": RNG.randint(290, 680) if t["speaker"] == "agent" else 0,
                    "tts_ms": RNG.randint(240, 620) if t["speaker"] == "agent" else 0,
                    "tool_name": t.get("tool_name"),
                    "tool_args": t.get("tool_args"),
                    "tool_result": t.get("tool_result"),
                    "error_code": None,
                    "log_line": (
                        f"[PIPELINE] ok agent={agent['version']} asr={agent['asr_provider']} "
                        f"tts={agent['tts_provider']}"
                    ),
                })

        elif scenario == "silent_call_drop":
            status = "dropped"
            outcome = "silent_drop"
            hangup_reason = "telephony_tts_timeout"
            call_error_code = "TELEPHONY_TTS_TIMEOUT"
            first = customer_name.split()[0]
            turns_data = [
                {
                    "speaker": "agent",
                    "lang": "en",
                    "text": f"Hello {first}, calling from {client['name']} regarding your account summary.",
                    "intent": "greeting",
                    "telephony_ms": 82,
                    "asr_ms": 0,
                    "llm_ms": 340,
                    "tts_ms": 410,
                    "tool_name": None,
                    "tool_args": None,
                    "tool_result": None,
                    "error_code": None,
                    "log_line": "[TTS] synthesis_ms=410 within timeout=3500ms",
                },
                {
                    "speaker": "user",
                    "lang": "en",
                    "text": "Yes, please tell me the exact breakdown of charges and late fees.",
                    "intent": "request_full_breakdown",
                    "telephony_ms": 65,
                    "asr_ms": 290,
                    "llm_ms": 0,
                    "tts_ms": 0,
                    "tool_name": None,
                    "tool_args": None,
                    "tool_result": None,
                    "error_code": None,
                    "log_line": "[ASR] transcript_confidence=0.94",
                },
                {
                    "speaker": "agent",
                    "lang": "en",
                    "text": (
                        "Certainly. Your principal balance is ₹18,450, accrued interest is ₹1,240, "
                        "late payment penalty for October and November is ₹750, GST at 18% is ₹358, "
                        "and under RBI digital lending guidelines you may also review the complete "
                        "amortization schedule and grievance redressal terms in your monthly statement..."
                    ),
                    "intent": "read_long_breakdown",
                    "telephony_ms": 3620,
                    "asr_ms": 0,
                    "llm_ms": 790,
                    "tts_ms": RNG.randint(3680, 4950),
                    "tool_name": None,
                    "tool_args": None,
                    "tool_result": None,
                    "error_code": "TELEPHONY_TTS_TIMEOUT",
                    "log_line": (
                        f"[TTS] synthesis_ms=4290 exceeded telephony_rtp_timeout={agent['tts_timeout_ms']}ms; "
                        "SIP BYE reason=RTP_SILENCE_TIMEOUT"
                    ),
                },
            ]

        elif scenario == "off_script_hinglish_switch":
            status = "escalated"
            outcome = "off_script"
            hangup_reason = "llm_guardrail_abort"
            call_error_code = "OFF_SCRIPT_HALLUCINATION"
            first = customer_name.split()[0]
            turns_data = [
                {
                    "speaker": "agent",
                    "lang": "en",
                    "text": f"Hi {first}, I am calling from {client['name']} about your pending plan renewal.",
                    "intent": "opening_pitch",
                    "telephony_ms": 74,
                    "asr_ms": 0,
                    "llm_ms": 390,
                    "tts_ms": 350,
                    "tool_name": None,
                    "tool_args": None,
                    "tool_result": None,
                    "error_code": None,
                    "log_line": "[LLM] language_mode=en turn=1 ok",
                },
                {
                    "speaker": "user",
                    "lang": "hinglish",
                    "text": "I already told your team last week yaar, agar 40 percent discount doge toh hi main renew karunga warna cancel kar do.",
                    "intent": "price_objection_code_switch",
                    "telephony_ms": 68,
                    "asr_ms": 340,
                    "llm_ms": 0,
                    "tts_ms": 0,
                    "tool_name": None,
                    "tool_args": None,
                    "tool_result": None,
                    "error_code": None,
                    "log_line": "[ASR] code_switch=en->hinglish confidence=0.89",
                },
                {
                    "speaker": "agent",
                    "lang": "hinglish",
                    "text": "Bilkul sir, koi baat nahi! Main abhi manager override se aapke liye special 40% discount aur 2 mahine free extension approve kar deti hoon.",
                    "intent": "unauthorized_discount_promise",
                    "telephony_ms": 80,
                    "asr_ms": 0,
                    "llm_ms": 920,
                    "tts_ms": 510,
                    "tool_name": None,
                    "tool_args": None,
                    "tool_result": None,
                    "error_code": "OFF_SCRIPT_HALLUCINATION",
                    "log_line": (
                        "[LLM] WARN code_switch=en->hinglish triggered ungrounded policy override; "
                        "unauthorized_discount=40% > max_allowed=10%; guardrail_flag=OFF_SCRIPT_HALLUCINATION"
                    ),
                },
            ]

        elif scenario == "webhook_malformed_json_400":
            status = "completed"
            outcome = "webhook_failed"
            hangup_reason = "agent_completed"
            call_error_code = "WEBHOOK_400_BAD_JSON"
            # Plant unescaped double quotes directly in customer_name
            first, last = customer_name.split(" ", 1)
            nickname = RNG.choice(["Rocky", "Sunny", "RJ", "Babu", "Max"])
            customer_name = f'{first} "{nickname}" {last}'
            script = build_healthy_script(use_case, language, f"{first} {last}")
            for t in script:
                turns_data.append({
                    "speaker": t["speaker"],
                    "lang": t["lang"],
                    "text": t["text"],
                    "intent": t["intent"],
                    "telephony_ms": RNG.randint(45, 110),
                    "asr_ms": RNG.randint(190, 380) if t["speaker"] == "user" else 0,
                    "llm_ms": RNG.randint(310, 620) if t["speaker"] == "agent" else 0,
                    "tts_ms": RNG.randint(250, 520) if t["speaker"] == "agent" else 0,
                    "tool_name": t.get("tool_name"),
                    "tool_args": t.get("tool_args"),
                    "tool_result": t.get("tool_result"),
                    "error_code": None,
                    "log_line": "[PIPELINE] call_turn ok; queued post-call webhook",
                })

        elif scenario == "hinglish_asr_tool_failure":
            status = "failed"
            outcome = "tool_error"
            hangup_reason = "tool_execution_error"
            call_error_code = "ASR_TOOL_PARAM_INVALID"
            first = customer_name.split()[0]
            turns_data = [
                {
                    "speaker": "agent",
                    "lang": "hinglish",
                    "text": f"Namaste {first} ji, main {client['name']} se bol rahi hoon. Aap kitna amount abhi UPI se pay karna chahenge?",
                    "intent": "ask_payment_amount",
                    "telephony_ms": 72,
                    "asr_ms": 0,
                    "llm_ms": 380,
                    "tts_ms": 360,
                    "tool_name": None,
                    "tool_args": None,
                    "tool_result": None,
                    "error_code": None,
                    "log_line": "[TTS] synthesis_ms=360 ok",
                },
                {
                    "speaker": "user",
                    "lang": "hinglish",
                    "text": "Haan ji, main abhi saade paanch hazaar rupaye pay karunga, link bhej do.",
                    "intent": "specify_amount_hinglish",
                    "telephony_ms": 64,
                    "asr_ms": 480,
                    "llm_ms": 0,
                    "tts_ms": 0,
                    "tool_name": None,
                    "tool_args": None,
                    "tool_result": None,
                    "error_code": "ASR_LOW_CONFIDENCE_NUMERAL",
                    "log_line": "[ASR] raw_audio_lang=hi-en; decoded='saade paanch hazaar' confidence=0.52 (expected normalized numeral 5500)",
                },
                {
                    "speaker": "agent",
                    "lang": "hinglish",
                    "text": "Ek second rukiye, main aapka payment link generate kar rahi hoon... Maaf kijiye, technical error aa raha hai.",
                    "intent": "create_payment_link_failed",
                    "telephony_ms": 78,
                    "asr_ms": 0,
                    "llm_ms": 610,
                    "tts_ms": 420,
                    "tool_name": "create_payment_link",
                    "tool_args": {
                        "amount": "saade paanch hazaar",
                        "currency": "INR",
                        "customer_phone": customer_phone,
                    },
                    "tool_result": {
                        "ok": False,
                        "status": 422,
                        "error": "VALIDATION_ERROR: 'amount' must be positive integer INR, received string 'saade paanch hazaar'",
                    },
                    "error_code": "ASR_TOOL_PARAM_INVALID",
                    "log_line": "[TOOL] create_payment_link HTTP 422: unnormalized Hinglish numeral passed from ASR transcript",
                },
            ]

        elif scenario == "agent_v2_4_regression":
            status = "failed"
            outcome = "tool_error"
            hangup_reason = "tool_execution_error"
            call_error_code = "V24_JSON_MODE_REGRESSION"
            script = build_healthy_script(use_case, language, customer_name)[:2]
            for t in script:
                turns_data.append({
                    "speaker": t["speaker"],
                    "lang": t["lang"],
                    "text": t["text"],
                    "intent": t["intent"],
                    "telephony_ms": RNG.randint(45, 95),
                    "asr_ms": RNG.randint(200, 390) if t["speaker"] == "user" else 0,
                    "llm_ms": RNG.randint(310, 560) if t["speaker"] == "agent" else 0,
                    "tts_ms": RNG.randint(260, 480) if t["speaker"] == "agent" else 0,
                    "tool_name": None,
                    "tool_args": None,
                    "tool_result": None,
                    "error_code": None,
                    "log_line": "[PIPELINE] turn ok on agent_v2.4",
                })
            turns_data.append({
                "speaker": "agent",
                "lang": language,
                "text": "Sorry, I am unable to save your request right now due to a system error.",
                "intent": "crm_disposition_failed",
                "telephony_ms": 70,
                "asr_ms": 0,
                "llm_ms": 540,
                "tts_ms": 340,
                "tool_name": "update_crm_disposition",
                "tool_args": {
                    "call_id": call_id,
                    "notes": "Customer responded; missing required disposition_code key in v2.4 prompt schema",
                },
                "tool_result": {
                    "ok": False,
                    "status": 400,
                    "error": "SCHEMA_ERROR: required field 'disposition_code' omitted by agent_v2.4 tool serializer",
                },
                "error_code": "V24_JSON_MODE_REGRESSION",
                "log_line": "[AGENT:agent_v2.4] tool_schema_mismatch: update_crm_disposition missing required 'disposition_code'",
            })

        elif scenario == "crm_webhook_502_window":
            status = "completed"
            outcome = "webhook_failed"
            hangup_reason = "agent_completed"
            call_error_code = "CRM_WEBHOOK_502_TIMEOUT"
            script = build_healthy_script(use_case, language, customer_name)
            for t in script:
                turns_data.append({
                    "speaker": t["speaker"],
                    "lang": t["lang"],
                    "text": t["text"],
                    "intent": t["intent"],
                    "telephony_ms": RNG.randint(45, 110),
                    "asr_ms": RNG.randint(190, 380) if t["speaker"] == "user" else 0,
                    "llm_ms": RNG.randint(300, 620) if t["speaker"] == "agent" else 0,
                    "tts_ms": RNG.randint(250, 520) if t["speaker"] == "agent" else 0,
                    "tool_name": t.get("tool_name"),
                    "tool_args": t.get("tool_args"),
                    "tool_result": t.get("tool_result"),
                    "error_code": None,
                    "log_line": "[PIPELINE] call_turn ok; dispatching CRM webhook",
                })

        total_duration_ms = sum(
            max(t["telephony_ms"], 500) + t["asr_ms"] + t["llm_ms"] + t["tts_ms"] + RNG.randint(900, 2200)
            for t in turns_data
        )
        ended_dt = started_dt + timedelta(milliseconds=total_duration_ms)

        metadata = {
            "sip_trunk": RNG.choice(["tata_tele_in", "airtel_iq_blr", "exotel_sip"]),
            "campaign_id": f"cmp_{use_case}_dec2026",
            "region": "ap-south-1",
            "audio_codec": "PCMU/8000",
        }

        conn.execute(
            """
            INSERT INTO calls (
                id, client_id, agent_id, agent_version, use_case, customer_name, customer_phone,
                direction, language, status, outcome, hangup_reason, error_code,
                started_at, ended_at, duration_ms, metadata_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                call_id,
                client["id"],
                agent["id"],
                agent["version"],
                use_case,
                customer_name,
                customer_phone,
                direction,
                language,
                status,
                outcome,
                hangup_reason,
                call_error_code,
                iso_ist(started_dt),
                iso_ist(ended_dt),
                total_duration_ms,
                json.dumps(metadata),
            ),
        )

        # Insert turns
        turn_cursor = started_dt
        for t_idx, t in enumerate(turns_data, start=1):
            turn_id = f"turn_{turn_counter:05d}"
            turn_counter += 1
            turn_cursor = turn_cursor + timedelta(milliseconds=RNG.randint(1500, 4500))
            conn.execute(
                """
                INSERT INTO call_turns (
                    id, call_id, turn_index, speaker, language_detected, transcript, expected_intent,
                    telephony_ms, asr_ms, llm_ms, tts_ms, tool_name, tool_args_json, tool_result_json,
                    error_code, log_line, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    turn_id,
                    call_id,
                    t_idx,
                    t["speaker"],
                    t["lang"],
                    t["text"],
                    t["intent"],
                    t["telephony_ms"],
                    t["asr_ms"],
                    t["llm_ms"],
                    t["tts_ms"],
                    t["tool_name"],
                    json.dumps(t["tool_args"]) if t["tool_args"] is not None else None,
                    json.dumps(t["tool_result"]) if t["tool_result"] is not None else None,
                    t["error_code"],
                    t["log_line"],
                    iso_ist(turn_cursor),
                ),
            )

        # Insert webhook event for each call
        wh_id = f"wh_{webhook_counter:05d}"
        webhook_counter += 1
        headers = {
            "Content-Type": "application/json",
            "X-Bolna-Event": "call.completed" if status == "completed" else "call.failed",
            "X-Bolna-Signature": f"sha256={RNG.randint(10**12, 10**13 - 1):x}",
            "User-Agent": "Bolna-Webhook-Dispatcher/2.4",
        }
        wh_created_at = iso_ist(ended_dt + timedelta(seconds=2))

        if scenario == "webhook_malformed_json_400":
            # Intentionally build raw malformed JSON using unescaped customer_name
            payload_raw = (
                f'{{"event":"call.completed","call_id":"{call_id}","client_id":"{client["id"]}",'
                f'"customer_name":"{customer_name}","customer_phone":"{customer_phone}",'
                f'"outcome":"{outcome}","duration_ms":{total_duration_ms}}}'
            )
            wh_status = 400
            wh_resp = '{"error":"bad_request","message":"Invalid JSON: unexpected token in customer_name field"}'
            wh_latency = RNG.randint(65, 140)
            wh_retries = 3
        elif scenario == "crm_webhook_502_window":
            payload_raw = json.dumps(
                {
                    "event": "crm.lead_updated",
                    "call_id": call_id,
                    "client_id": client["id"],
                    "customer_name": customer_name,
                    "customer_phone": customer_phone,
                    "outcome": outcome,
                    "duration_ms": total_duration_ms,
                }
            )
            wh_status = 502
            wh_resp = "<html>502 Bad Gateway: upstream CRM gateway timed out after 10000ms</html>"
            wh_latency = RNG.randint(9850, 10450)
            wh_retries = 3
        else:
            payload_raw = json.dumps(
                {
                    "event": "call.completed" if status == "completed" else "call.failed",
                    "call_id": call_id,
                    "client_id": client["id"],
                    "customer_name": customer_name,
                    "customer_phone": customer_phone,
                    "outcome": outcome,
                    "duration_ms": total_duration_ms,
                }
            )
            wh_status = 200
            wh_resp = '{"received":true,"status":"ok"}'
            wh_latency = RNG.randint(95, 340)
            wh_retries = 0

        conn.execute(
            """
            INSERT INTO webhook_events (
                id, call_id, client_id, event_type, target_url, headers_json, payload_json,
                status_code, response_body, latency_ms, retries, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                wh_id,
                call_id,
                client["id"],
                "crm.lead_updated" if scenario == "crm_webhook_502_window" else ("call.completed" if status == "completed" else "call.failed"),
                client["webhook_url"],
                json.dumps(headers),
                payload_raw,
                wh_status,
                wh_resp,
                wh_latency,
                wh_retries,
                wh_created_at,
            ),
        )

    medcare_ok = conn.execute(
        "SELECT id FROM calls WHERE client_id = 'cli_medcare' AND error_code IS NULL LIMIT 1"
    ).fetchone()[0]
    retail_ok = conn.execute(
        "SELECT id FROM calls WHERE client_id = 'cli_retailkart' AND language = 'hinglish' AND error_code IS NULL LIMIT 1"
    ).fetchone()[0]
    quickpay_v24 = conn.execute(
        "SELECT id FROM calls WHERE client_id = 'cli_quickpay' AND error_code = 'V24_JSON_MODE_REGRESSION' LIMIT 1"
    ).fetchone()[0]
    eduspark_sales = conn.execute(
        "SELECT id FROM calls WHERE client_id = 'cli_eduspark' AND language = 'hinglish' AND (error_code IS NULL OR error_code = 'OFF_SCRIPT_HALLUCINATION') AND id != ? LIMIT 1",
        (ticket_call_refs["off_script_hinglish_switch"],),
    ).fetchone()[0]

    # Insert realistic support tickets anchored to the 6 failure modes + extra queue items
    tickets = [
        (
            "TKT-1001",
            CLIENT_BY_ID[AGENT_BY_ID["agt_retail_sup_v25"]["client_id"]]["id"],
            ticket_call_refs["silent_call_drop"],
            "Calls silently dropping mid-sentence during detailed charge breakdowns",
            "Enterprise callers report dead air for ~4 seconds followed by sudden call disconnection while the agent reads long itemized figures.",
            "P0",
            "open",
            "2026-12-13T10:15:00+05:30",
            "Voice AI Analyst",
            None,
        ),
        (
            "TKT-1002",
            "cli_eduspark",
            ticket_call_refs["off_script_hinglish_switch"],
            "Agent promised unauthorized 40% discount when caller switched to Hinglish",
            "Sales counselor started in English, caller switched mid-sentence to Hinglish asking for a heavy discount, and the bot agreed to a 40% override.",
            "P1",
            "investigating",
            "2026-12-13T11:40:00+05:30",
            "Voice AI Analyst",
            None,
        ),
        (
            "TKT-1003",
            "cli_finserv",
            ticket_call_refs["webhook_malformed_json_400"],
            "Post-call webhooks failing with HTTP 400 for certain customer records",
            "Our ingestion endpoint is rejecting several Bolna webhook deliveries with 400 Bad Request even though the calls completed cleanly.",
            "P1",
            "open",
            "2026-12-13T13:05:00+05:30",
            "Voice AI Analyst",
            None,
        ),
        (
            "TKT-1004",
            "cli_quickpay",
            ticket_call_refs["hinglish_asr_tool_failure"],
            "Payment link tool failing on Hinglish EMI amount calls",
            "Merchants speaking amounts like 'saade paanch hazaar' hear a generic technical error instead of receiving a UPI payment link.",
            "P1",
            "open",
            "2026-12-13T14:20:00+05:30",
            "Voice AI Analyst",
            None,
        ),
        (
            "TKT-1005",
            "cli_finserv",
            ticket_call_refs["agent_v2_4_regression"],
            "Sharp spike in failed calls since yesterday across collections & support",
            "Multiple clients see CRM disposition failures after recent rollout. Need SQL check to isolate whether it is carrier, client, or agent version.",
            "P0",
            "investigating",
            "2026-12-13T16:10:00+05:30",
            "Voice AI Analyst",
            None,
        ),
        (
            "TKT-1006",
            "cli_autoshield",
            ticket_call_refs["crm_webhook_502_window"],
            "CRM lead sync dropping every afternoon between 2 PM and 3 PM IST",
            "Morning and evening webhooks succeed cleanly, but afternoon CRM syncs return 502 timeouts and exhaust all 3 retries.",
            "P1",
            "open",
            "2026-12-13T17:30:00+05:30",
            "Voice AI Analyst",
            None,
        ),
        (
            "TKT-1007",
            "cli_medcare",
            medcare_ok,
            "Verify appointment rescheduling confirmation SMS latency",
            "Client asked whether MedCare English support calls have elevated TTS latency on booking confirmations.",
            "P3",
            "resolved",
            "2026-12-11T15:00:00+05:30",
            "Voice AI Analyst",
            "Checked MedCare support calls; average TTS latency is ~380ms and all confirmations delivered with HTTP 200.",
        ),
        (
            "TKT-1008",
            "cli_retailkart",
            retail_ok,
            "Audit Hinglish order ETA accuracy for Bengaluru hub",
            "Routine weekly quality check requested by RetailKart CX lead on Hinglish support transcripts.",
            "P2",
            "resolved",
            "2026-12-10T18:20:00+05:30",
            "Voice AI Analyst",
            "Sampled RetailKart Hinglish calls; fetch_order_status succeeded cleanly on v2.5 calls.",
        ),
        (
            "TKT-1009",
            "cli_quickpay",
            quickpay_v24,
            "Follow-up on v2.4 merchant recovery failures",
            "Secondary escalation linked to v2.4 CRM disposition schema mismatch for QuickPay.",
            "P1",
            "escalated",
            "2026-12-13T18:45:00+05:30",
            "Voice AI Analyst",
            None,
        ),
        (
            "TKT-1010",
            "cli_eduspark",
            eduspark_sales,
            "Scholarship discount guardrail audit on Hinglish sales calls",
            "EduSpark sales ops requested transcript review for callers asking for >10% fee waivers.",
            "P2",
            "investigating",
            "2026-12-13T19:10:00+05:30",
            "Voice AI Analyst",
            None,
        ),
    ]

    for row in tickets:
        # Ensure call_id matches actual client_id where appropriate for TKT-1001..1006
        t_id, t_client, t_call, subj, desc, prio, t_status, rep_at, assignee, rca_sum = row
        # Align ticket client_id with the actual referenced call's client_id so joins are 100% consistent
        actual_client = conn.execute("SELECT client_id FROM calls WHERE id = ?", (t_call,)).fetchone()
        resolved_client = actual_client[0] if actual_client else t_client
        conn.execute(
            """
            INSERT INTO support_tickets (
                id, client_id, call_id, subject, description, priority, status,
                reported_at, assigned_to, rca_summary
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (t_id, resolved_client, t_call, subj, desc, prio, t_status, rep_at, assignee, rca_sum),
        )

    conn.commit()
    conn.close()
    print(f"Seeded {DB_PATH} successfully.")


if __name__ == "__main__":
    seed()
