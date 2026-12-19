"use client";

import React, { useEffect, useState } from "react";
import {
  Check,
  Copy,
  FileText,
  FlaskConical,
  Play,
  Send,
  ShieldCheck,
  Sparkles,
  Webhook,
} from "lucide-react";
import { generateRca, replayWebhook, reproduceSandbox } from "@/lib/api";
import type {
  CallDetailResponse,
  RcaGenerateResponse,
  SandboxReproduceResponse,
  WebhookReplayResponse,
} from "@/lib/types";

interface OpsLabViewProps {
  activeSubTab: "webhook" | "sandbox" | "rca";
  onSubTabChange: (tab: "webhook" | "sandbox" | "rca") => void;
  callData: CallDetailResponse | null;
  selectedTicketId: string | null;
  pinnedSqlEvidence: string[];
  onBackendError: (err: unknown) => void;
}

export function OpsLabView({
  activeSubTab,
  onSubTabChange,
  callData,
  selectedTicketId,
  pinnedSqlEvidence,
  onBackendError,
}: OpsLabViewProps) {
  // Webhook replay state
  const primaryWebhook = callData?.webhooks[0] ?? null;
  const [payloadDraft, setPayloadDraft] = useState("");
  const [sanitizeJson, setSanitizeJson] = useState(true);
  const [bypassWindow, setBypassWindow] = useState(false);
  const [webhookBusy, setWebhookBusy] = useState(false);
  const [webhookResult, setWebhookResult] = useState<WebhookReplayResponse | null>(null);

  // Sandbox state
  const [promptDraft, setPromptDraft] = useState("");
  const [asrOverride, setAsrOverride] = useState("");
  const [ttsTimeoutOverride, setTtsTimeoutOverride] = useState<number>(3500);
  const [sandboxBusy, setSandboxBusy] = useState(false);
  const [sandboxResult, setSandboxResult] = useState<SandboxReproduceResponse | null>(null);

  // RCA state
  const [analystNotes, setAnalystNotes] = useState("");
  const [rcaBusy, setRcaBusy] = useState(false);
  const [rcaResult, setRcaResult] = useState<RcaGenerateResponse | null>(null);
  const [rcaAudienceTab, setRcaAudienceTab] = useState<"client" | "engineering">("client");
  const [copiedKey, setCopiedKey] = useState<string | null>(null);

  useEffect(() => {
    if (callData) {
      setPayloadDraft(callData.webhooks[0]?.payload_raw ?? "");
      setBypassWindow(callData.webhooks[0]?.status_code === 502);
      setWebhookResult(null);

      setPromptDraft(callData.agent.system_prompt);
      setAsrOverride("");
      setTtsTimeoutOverride(callData.agent.tts_timeout_ms);
      setSandboxResult(null);

      setRcaResult(null);
    }
  }, [callData]);

  const handleReplay = async () => {
    if (!primaryWebhook) return;
    setWebhookBusy(true);
    try {
      const res = await replayWebhook({
        webhook_event_id: primaryWebhook.id,
        override_payload_raw:
          payloadDraft !== primaryWebhook.payload_raw ? payloadDraft : null,
        override_headers: bypassWindow
          ? { "X-Bypass-Batch-Window": "true" }
          : null,
        sanitize_json: sanitizeJson,
      });
      setWebhookResult(res);
    } catch (err) {
      onBackendError(err);
    } finally {
      setWebhookBusy(false);
    }
  };

  const handleSandbox = async () => {
    if (!callData) return;
    setSandboxBusy(true);
    try {
      const res = await reproduceSandbox({
        call_id: callData.call.id,
        override_system_prompt: promptDraft.trim() || null,
        override_asr_transcript: asrOverride.trim() || null,
        override_tts_timeout_ms: ttsTimeoutOverride,
      });
      setSandboxResult(res);
    } catch (err) {
      onBackendError(err);
    } finally {
      setSandboxBusy(false);
    }
  };

  const handleGenerateRca = async () => {
    if (!callData) return;
    setRcaBusy(true);
    try {
      const res = await generateRca({
        ticket_id: selectedTicketId ?? callData.related_tickets[0]?.id ?? null,
        call_id: callData.call.id,
        analyst_notes: analystNotes.trim() || null,
        sql_evidence: pinnedSqlEvidence,
        audience: "both",
      });
      setRcaResult(res);
    } catch (err) {
      onBackendError(err);
    } finally {
      setRcaBusy(false);
    }
  };

  const copyText = async (key: string, text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedKey(key);
      setTimeout(() => setCopiedKey(null), 1800);
    } catch {
      // Clipboard API fallback ignored if blocked
    }
  };

  if (!callData) {
    return (
      <div className="rounded-xl border border-obsidian-700 bg-obsidian-900/70 p-10 text-center text-sm text-slate-400">
        Load a call in the Ticket Queue or Call Inspector first to replay webhooks, test prompt fixes, or generate an RCA.
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {/* Sub-navigation */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-obsidian-700 bg-obsidian-900/90 p-4">
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => onSubTabChange("webhook")}
            className={`inline-flex items-center gap-1.5 rounded-lg border px-3.5 py-2 text-xs font-semibold transition ${
              activeSubTab === "webhook"
                ? "border-amber-500/60 bg-amber-500/15 text-amber-200"
                : "border-obsidian-700 bg-obsidian-950 text-slate-400 hover:text-white"
            }`}
          >
            <Webhook className="h-4 w-4" />
            Webhook Replay
          </button>
          <button
            type="button"
            onClick={() => onSubTabChange("sandbox")}
            className={`inline-flex items-center gap-1.5 rounded-lg border px-3.5 py-2 text-xs font-semibold transition ${
              activeSubTab === "sandbox"
                ? "border-emerald-500/60 bg-emerald-500/15 text-emerald-200"
                : "border-obsidian-700 bg-obsidian-950 text-slate-400 hover:text-white"
            }`}
          >
            <FlaskConical className="h-4 w-4" />
            Prompt Sandbox
          </button>
          <button
            type="button"
            onClick={() => onSubTabChange("rca")}
            className={`inline-flex items-center gap-1.5 rounded-lg border px-3.5 py-2 text-xs font-semibold transition ${
              activeSubTab === "rca"
                ? "border-indigo-500/60 bg-indigo-500/15 text-indigo-200"
                : "border-obsidian-700 bg-obsidian-950 text-slate-400 hover:text-white"
            }`}
          >
            <FileText className="h-4 w-4" />
            RCA Generator
          </button>
        </div>

        <div className="flex items-center gap-2 font-mono text-xs">
          <span className="rounded border border-cyan-500/30 bg-cyan-500/10 px-2.5 py-1 text-cyan-300">
            {callData.call.id}
          </span>
          <span className="rounded border border-obsidian-700 bg-obsidian-950 px-2.5 py-1 text-slate-300">
            {callData.call.error_code ?? "HEALTHY"}
          </span>
        </div>
      </div>

      {/* TAB 1: WEBHOOK REPLAY */}
      {activeSubTab === "webhook" && (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          <div className="space-y-3 rounded-xl border border-obsidian-700 bg-obsidian-900/80 p-4">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-white">Stored Webhook Payload</h3>
              {primaryWebhook && (
                <span
                  className={`rounded border px-2 py-0.5 font-mono text-xs font-semibold ${
                    primaryWebhook.status_code >= 400
                      ? "border-rose-500/40 bg-rose-500/15 text-rose-300"
                      : "border-emerald-500/40 bg-emerald-500/15 text-emerald-300"
                  }`}
                >
                  Original HTTP {primaryWebhook.status_code}
                </span>
              )}
            </div>

            {primaryWebhook ? (
              <>
                <div className="font-mono text-[11px] text-slate-400">
                  {primaryWebhook.id} → {primaryWebhook.target_url} ({primaryWebhook.created_at})
                </div>

                <textarea
                  value={payloadDraft}
                  onChange={(e) => setPayloadDraft(e.target.value)}
                  rows={8}
                  spellCheck={false}
                  className="w-full rounded-lg border border-obsidian-700 bg-obsidian-950 p-3 font-mono text-xs text-amber-200 focus:border-amber-500 focus:outline-none"
                />

                <div className="flex flex-wrap items-center gap-4 text-xs text-slate-300">
                  <label className="inline-flex cursor-pointer items-center gap-2">
                    <input
                      type="checkbox"
                      checked={sanitizeJson}
                      onChange={(e) => setSanitizeJson(e.target.checked)}
                      className="h-4 w-4 rounded border-obsidian-700 bg-obsidian-950 text-amber-500"
                    />
                    Auto-sanitize JSON (`sanitize_json`)
                  </label>
                  <label className="inline-flex cursor-pointer items-center gap-2">
                    <input
                      type="checkbox"
                      checked={bypassWindow}
                      onChange={(e) => setBypassWindow(e.target.checked)}
                      className="h-4 w-4 rounded border-obsidian-700 bg-obsidian-950 text-amber-500"
                    />
                    Bypass 14:00–15:00 IST window
                  </label>
                </div>

                <button
                  type="button"
                  onClick={() => void handleReplay()}
                  disabled={webhookBusy}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-amber-600 px-4 py-2 text-xs font-semibold text-white hover:bg-amber-500 disabled:opacity-50"
                >
                  <Send className="h-3.5 w-3.5" />
                  {webhookBusy ? "Replaying..." : "Replay Against Mock CRM"}
                </button>
              </>
            ) : (
              <p className="text-xs text-slate-400">No webhook events recorded for this call.</p>
            )}
          </div>

          <div className="space-y-3 rounded-xl border border-obsidian-700 bg-obsidian-900/80 p-4">
            <h3 className="text-sm font-semibold text-white">Live Replay Result</h3>
            {!webhookResult ? (
              <div className="rounded-lg border border-dashed border-obsidian-700 bg-obsidian-950/60 p-8 text-center text-xs text-slate-400">
                Click &ldquo;Replay Against Mock CRM&rdquo; to validate JSON syntax and compare HTTP status diff.
              </div>
            ) : (
              <div className="space-y-3">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="rounded border border-rose-500/40 bg-rose-500/15 px-2.5 py-1 font-mono text-xs text-rose-300">
                    HTTP {webhookResult.original_status_code}
                  </span>
                  <span className="text-slate-400">→</span>
                  <span
                    className={`rounded border px-2.5 py-1 font-mono text-xs font-semibold ${
                      webhookResult.replay_status_code === 200
                        ? "border-emerald-500/50 bg-emerald-500/20 text-emerald-300"
                        : "border-rose-500/50 bg-rose-500/20 text-rose-300"
                    }`}
                  >
                    HTTP {webhookResult.replay_status_code}
                  </span>
                  <span className="font-mono text-xs text-slate-400">
                    ({webhookResult.latency_ms} ms)
                  </span>
                  <span
                    className={`rounded px-2 py-0.5 font-mono text-[11px] ${
                      webhookResult.payload_valid_json
                        ? "bg-emerald-500/10 text-emerald-300"
                        : "bg-rose-500/10 text-rose-300"
                    }`}
                  >
                    {webhookResult.payload_valid_json ? "Valid JSON" : "Invalid JSON"}
                  </span>
                </div>

                <div className="rounded-lg border border-obsidian-700 bg-obsidian-950 p-3 text-xs text-slate-200">
                  {webhookResult.diff_notes}
                </div>

                {webhookResult.validation_error && (
                  <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 font-mono text-xs text-rose-300">
                    {webhookResult.validation_error}
                  </div>
                )}

                <div>
                  <div className="mb-1 text-[11px] uppercase tracking-wider text-slate-400">
                    Mock CRM Response Body
                  </div>
                  <pre className="overflow-x-auto rounded-lg border border-obsidian-700 bg-obsidian-950 p-3 font-mono text-xs text-emerald-200">
                    {webhookResult.simulated_response_body}
                  </pre>
                </div>

                <div>
                  <div className="mb-1 text-[11px] uppercase tracking-wider text-slate-400">
                    Replayed Payload
                  </div>
                  <pre className="overflow-x-auto rounded-lg border border-obsidian-700 bg-obsidian-950 p-3 font-mono text-xs text-slate-300">
                    {webhookResult.replayed_payload_raw}
                  </pre>
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB 2: PROMPT SANDBOX */}
      {activeSubTab === "sandbox" && (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          <div className="space-y-3 rounded-xl border border-obsidian-700 bg-obsidian-900/80 p-4">
            <h3 className="text-sm font-semibold text-white">
              Reproduce &amp; Test Fix ({callData.agent.name})
            </h3>
            <div>
              <label className="mb-1 block text-xs text-slate-400">
                Override System Prompt
              </label>
              <textarea
                value={promptDraft}
                onChange={(e) => setPromptDraft(e.target.value)}
                rows={6}
                className="w-full rounded-lg border border-obsidian-700 bg-obsidian-950 p-3 text-xs leading-relaxed text-slate-200 focus:border-emerald-500 focus:outline-none"
              />
            </div>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-xs text-slate-400">
                  Override ASR Transcript (optional)
                </label>
                <input
                  type="text"
                  value={asrOverride}
                  onChange={(e) => setAsrOverride(e.target.value)}
                  placeholder="e.g. Pay 5500 INR via UPI"
                  className="w-full rounded-lg border border-obsidian-700 bg-obsidian-950 px-3 py-1.5 text-xs text-slate-200 focus:border-emerald-500 focus:outline-none"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs text-slate-400">
                  TTS Timeout Threshold (ms)
                </label>
                <input
                  type="number"
                  min={500}
                  max={15000}
                  value={ttsTimeoutOverride}
                  onChange={(e) => setTtsTimeoutOverride(Number(e.target.value) || 3500)}
                  className="w-full rounded-lg border border-obsidian-700 bg-obsidian-950 px-3 py-1.5 font-mono text-xs text-slate-200 focus:border-emerald-500 focus:outline-none"
                />
              </div>
            </div>

            <div className="flex flex-wrap gap-2 text-[11px]">
              <button
                type="button"
                onClick={() =>
                  setPromptDraft(
                    `${callData.agent.system_prompt} Be concise, stream short 2-sentence chunks, normalize Hinglish numerals to integer INR, include disposition_code, and strictly enforce Hinglish code-switch 10% max discount guardrails.`
                  )
                }
                className="rounded border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-1 text-emerald-300 hover:bg-emerald-500/20"
              >
                Apply Recommended Guardrail Patch
              </button>
            </div>

            <button
              type="button"
              onClick={() => void handleSandbox()}
              disabled={sandboxBusy}
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-500 disabled:opacity-50"
            >
              <Play className="h-3.5 w-3.5" />
              {sandboxBusy ? "Running Sandbox..." : "Reproduce Turn"}
            </button>
          </div>

          <div className="space-y-3 rounded-xl border border-obsidian-700 bg-obsidian-900/80 p-4">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-white">Sandbox Verification</h3>
              {sandboxResult && (
                <span className="rounded border border-obsidian-700 bg-obsidian-950 px-2 py-0.5 font-mono text-[11px] text-slate-300">
                  mode: {sandboxResult.mode}
                </span>
              )}
            </div>

            {!sandboxResult ? (
              <div className="rounded-lg border border-dashed border-obsidian-700 bg-obsidian-950/60 p-8 text-center text-xs text-slate-400">
                Edit the prompt/ASR/TTS settings and click &ldquo;Reproduce Turn&rdquo; to verify your fix.
              </div>
            ) : (
              <div className="space-y-3">
                <div className="rounded-lg border border-rose-500/30 bg-rose-950/20 p-3">
                  <div className="flex items-center justify-between text-xs font-semibold text-rose-300">
                    <span>Original Failing Turn</span>
                    <span className="font-mono">
                      {sandboxResult.original_outcome.error_code ?? "NO_ERROR"}
                    </span>
                  </div>
                  <p className="mt-1.5 text-xs text-slate-200">
                    {sandboxResult.original_outcome.transcript}
                  </p>
                </div>

                <div
                  className={`rounded-lg border p-3 ${
                    sandboxResult.reproduced_outcome.passed
                      ? "border-emerald-500/40 bg-emerald-950/20"
                      : "border-amber-500/40 bg-amber-950/20"
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                    <span className="inline-flex items-center gap-1.5 font-semibold text-white">
                      <ShieldCheck className="h-4 w-4 text-emerald-400" />
                      Reproduced Outcome:{" "}
                      <span
                        className={
                          sandboxResult.reproduced_outcome.passed
                            ? "text-emerald-300"
                            : "text-amber-300"
                        }
                      >
                        {sandboxResult.reproduced_outcome.passed ? "PASSED" : "STILL FAILING"}
                      </span>
                    </span>
                    <span className="font-mono text-[11px] text-slate-300">
                      tts_est={sandboxResult.reproduced_outcome.estimated_tts_ms}ms | lang=
                      {sandboxResult.reproduced_outcome.language_detected}
                    </span>
                  </div>
                  <p className="mt-2 text-xs leading-relaxed text-slate-100">
                    {sandboxResult.reproduced_outcome.agent_response}
                  </p>
                  {sandboxResult.reproduced_outcome.tool_call && (
                    <pre className="mt-2 overflow-x-auto rounded bg-obsidian-950 p-2 font-mono text-[11px] text-cyan-200">
                      {JSON.stringify(sandboxResult.reproduced_outcome.tool_call, null, 2)}
                    </pre>
                  )}
                  <div className="mt-2 text-xs text-slate-300">
                    {sandboxResult.reproduced_outcome.notes}
                  </div>
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB 3: RCA GENERATOR */}
      {activeSubTab === "rca" && (
        <div className="space-y-4">
          <div className="rounded-xl border border-obsidian-700 bg-obsidian-900/80 p-4 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Sparkles className="h-4 w-4 text-indigo-400" />
                <h3 className="text-sm font-semibold text-white">
                  Generate Structured Client &amp; Engineering RCA
                </h3>
              </div>
              {selectedTicketId && (
                <span className="rounded border border-indigo-500/30 bg-indigo-500/10 px-2 py-0.5 font-mono text-xs text-indigo-200">
                  Linked Ticket: {selectedTicketId}
                </span>
              )}
            </div>

            <textarea
              value={analystNotes}
              onChange={(e) => setAnalystNotes(e.target.value)}
              rows={2}
              placeholder="Optional analyst notes (e.g. Verified webhook fix via replay and sandbox prompt patch)..."
              className="w-full rounded-lg border border-obsidian-700 bg-obsidian-950 p-2.5 text-xs text-slate-200 placeholder-slate-500 focus:border-indigo-500 focus:outline-none"
            />

            {pinnedSqlEvidence.length > 0 && (
              <div className="rounded-lg border border-obsidian-700 bg-obsidian-950 p-2.5 font-mono text-[11px] text-emerald-300">
                Pinned SQL Evidence ({pinnedSqlEvidence.length}): {pinnedSqlEvidence.join(" // ")}
              </div>
            )}

            <button
              type="button"
              onClick={() => void handleGenerateRca()}
              disabled={rcaBusy}
              className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-500 disabled:opacity-50"
            >
              <Sparkles className="h-3.5 w-3.5" />
              {rcaBusy ? "Synthesizing RCA..." : "Generate Client + Engineering RCA"}
            </button>
          </div>

          {rcaResult && (
            <div className="rounded-xl border border-obsidian-700 bg-obsidian-900/90 p-5 space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="rounded border border-rose-500/40 bg-rose-500/15 px-2 py-0.5 font-mono text-xs font-semibold text-rose-300">
                      {rcaResult.severity}
                    </span>
                    <span className="rounded border border-cyan-500/30 bg-cyan-500/10 px-2 py-0.5 font-mono text-xs text-cyan-300">
                      component: {rcaResult.failing_component}
                    </span>
                    {rcaResult.failing_turn_index !== null && (
                      <span className="rounded border border-obsidian-700 bg-obsidian-800 px-2 py-0.5 font-mono text-xs text-slate-300">
                        turn #{rcaResult.failing_turn_index}
                      </span>
                    )}
                    {rcaResult.kb_article_slug && (
                      <span className="rounded border border-indigo-500/30 bg-indigo-500/10 px-2 py-0.5 font-mono text-xs text-indigo-300">
                        kb: {rcaResult.kb_article_slug}
                      </span>
                    )}
                  </div>
                  <h4 className="mt-2 text-base font-semibold text-white">{rcaResult.title}</h4>
                  <p className="mt-1 text-xs leading-relaxed text-slate-300">
                    {rcaResult.root_cause}
                  </p>
                </div>

                <span className="rounded border border-obsidian-700 bg-obsidian-950 px-2.5 py-1 font-mono text-[11px] text-slate-400">
                  {rcaResult.mode}
                </span>
              </div>

              {/* Switchable Audience Tabs */}
              <div className="flex items-center justify-between border-b border-obsidian-700 pb-2">
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() => setRcaAudienceTab("client")}
                    className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                      rcaAudienceTab === "client"
                        ? "bg-indigo-600 text-white"
                        : "bg-obsidian-950 text-slate-400 hover:text-white"
                    }`}
                  >
                    Client-Facing RCA
                  </button>
                  <button
                    type="button"
                    onClick={() => setRcaAudienceTab("engineering")}
                    className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                      rcaAudienceTab === "engineering"
                        ? "bg-indigo-600 text-white"
                        : "bg-obsidian-950 text-slate-400 hover:text-white"
                    }`}
                  >
                    Engineering Escalation
                  </button>
                </div>

                <button
                  type="button"
                  onClick={() => {
                    const text =
                      rcaAudienceTab === "client"
                        ? `${rcaResult.title}\n\n${rcaResult.client_rca}\n\nEvidence:\n${rcaResult.evidence
                            .map((e) => `- ${e}`)
                            .join("\n")}`
                        : `[${rcaResult.severity}] ${rcaResult.engineering_escalation.summary}\n\nRoot Cause: ${rcaResult.root_cause}\nScope: ${rcaResult.engineering_escalation.affected_scope}\n\nRepro Steps:\n${rcaResult.engineering_escalation.repro_steps
                            .map((s, i) => `${i + 1}. ${s}`)
                            .join("\n")}\n\nRecommended Fix:\n${rcaResult.engineering_escalation.recommended_fix}`;
                    void copyText(rcaAudienceTab, text);
                  }}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-obsidian-700 bg-obsidian-950 px-3 py-1.5 text-xs font-medium text-slate-200 hover:border-indigo-500/50"
                >
                  {copiedKey === rcaAudienceTab ? (
                    <>
                      <Check className="h-3.5 w-3.5 text-emerald-400" />
                      Copied
                    </>
                  ) : (
                    <>
                      <Copy className="h-3.5 w-3.5" />
                      Copy {rcaAudienceTab === "client" ? "Client RCA" : "Escalation"}
                    </>
                  )}
                </button>
              </div>

              {rcaAudienceTab === "client" ? (
                <div className="space-y-3">
                  <div className="rounded-lg border border-obsidian-700 bg-obsidian-950 p-4 text-sm leading-relaxed text-slate-200">
                    {rcaResult.client_rca}
                  </div>
                  <div>
                    <div className="mb-1.5 text-xs font-semibold uppercase tracking-wider text-slate-400">
                      Supporting Evidence
                    </div>
                    <ul className="space-y-1.5 font-mono text-xs text-slate-300">
                      {rcaResult.evidence.map((ev, i) => (
                        <li
                          key={i}
                          className="rounded border border-obsidian-800 bg-obsidian-950/70 px-3 py-2"
                        >
                          {ev}
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>
              ) : (
                <div className="space-y-3 text-xs">
                  <div className="rounded-lg border border-obsidian-700 bg-obsidian-950 p-3.5">
                    <div className="font-semibold text-indigo-300">Summary</div>
                    <div className="mt-1 text-slate-200">
                      {rcaResult.engineering_escalation.summary}
                    </div>
                  </div>
                  <div className="rounded-lg border border-obsidian-700 bg-obsidian-950 p-3.5">
                    <div className="font-semibold text-indigo-300">Steps to Reproduce</div>
                    <ol className="mt-1.5 list-inside list-decimal space-y-1 font-mono text-slate-200">
                      {rcaResult.engineering_escalation.repro_steps.map((step, i) => (
                        <li key={i}>{step}</li>
                      ))}
                    </ol>
                  </div>
                  <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                    <div className="rounded-lg border border-obsidian-700 bg-obsidian-950 p-3.5">
                      <div className="font-semibold text-emerald-300">Recommended Fix</div>
                      <div className="mt-1 leading-relaxed text-slate-200">
                        {rcaResult.engineering_escalation.recommended_fix}
                      </div>
                    </div>
                    <div className="rounded-lg border border-obsidian-700 bg-obsidian-950 p-3.5">
                      <div className="font-semibold text-amber-300">Affected Scope</div>
                      <div className="mt-1 leading-relaxed text-slate-200">
                        {rcaResult.engineering_escalation.affected_scope}
                      </div>
                    </div>
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
