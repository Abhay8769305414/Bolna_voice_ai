"use client";

import React, { useEffect, useState } from "react";
import {
  Activity,
  AlertOctagon,
  Bot,
  Clock,
  FileCode2,
  FlaskConical,
  PhoneCall,
  Terminal,
  User,
  Webhook,
} from "lucide-react";
import type { CallDetailResponse, CallTurnItem } from "@/lib/types";

interface CallInspectorViewProps {
  callData: CallDetailResponse | null;
  loading: boolean;
  activeCallId: string;
  onLoadCall: (callId: string) => void;
  onOpenLabTab: (tab: "webhook" | "sandbox" | "rca") => void;
}

const SPEAKER_BADGE: Record<CallTurnItem["speaker"], string> = {
  agent: "border-indigo-500/40 bg-indigo-500/15 text-indigo-300",
  user: "border-emerald-500/40 bg-emerald-500/15 text-emerald-300",
  system: "border-amber-500/40 bg-amber-500/15 text-amber-300",
};

export function CallInspectorView({
  callData,
  loading,
  activeCallId,
  onLoadCall,
  onOpenLabTab,
}: CallInspectorViewProps) {
  const [callInput, setCallInput] = useState(activeCallId);

  useEffect(() => {
    setCallInput(activeCallId);
  }, [activeCallId]);

  const handleJump = (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = callInput.trim();
    if (trimmed) onLoadCall(trimmed);
  };

  const maxTurnTotal = callData
    ? Math.max(...callData.turns.map((t) => Math.max(t.total_turn_ms, 1)), 4000)
    : 4000;

  return (
    <div className="space-y-4">
      {/* Header & Call Selector */}
      <div className="flex flex-col gap-3 rounded-xl border border-obsidian-700 bg-obsidian-900/90 p-4 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <PhoneCall className="h-5 w-5 text-cyan-400" />
            <h2 className="text-lg font-semibold text-white">Split-Screen Call Inspector</h2>
            {callData && (
              <>
                <span className="rounded border border-cyan-500/40 bg-cyan-500/10 px-2 py-0.5 font-mono text-xs text-cyan-300">
                  {callData.call.id}
                </span>
                <span
                  className={`rounded border px-2 py-0.5 font-mono text-xs ${
                    callData.call.error_code
                      ? "border-rose-500/40 bg-rose-500/15 text-rose-300"
                      : "border-emerald-500/40 bg-emerald-500/15 text-emerald-300"
                  }`}
                >
                  {callData.call.error_code ?? "HEALTHY"}
                </span>
              </>
            )}
          </div>
          <p className="mt-1 text-xs text-slate-400">
            Inspect English/Hinglish transcripts alongside per-turn Telephony → ASR → LLM → TTS latency waterfalls.
          </p>
        </div>

        <form onSubmit={handleJump} className="flex flex-wrap items-center gap-2">
          <input
            type="text"
            value={callInput}
            onChange={(e) => setCallInput(e.target.value)}
            placeholder="call_0001"
            className="w-36 rounded-lg border border-obsidian-700 bg-obsidian-950 px-3 py-1.5 font-mono text-xs text-slate-200 focus:border-cyan-500 focus:outline-none"
          />
          <button
            type="submit"
            disabled={loading}
            className="rounded-lg border border-cyan-500/40 bg-cyan-500/15 px-3 py-1.5 text-xs font-medium text-cyan-200 hover:bg-cyan-500/25 disabled:opacity-50"
          >
            {loading ? "Loading..." : "Load Call"}
          </button>
          <div className="flex items-center gap-1 border-l border-obsidian-700 pl-2">
            <button
              type="button"
              onClick={() => onOpenLabTab("webhook")}
              className="inline-flex items-center gap-1 rounded-lg border border-obsidian-700 bg-obsidian-800 px-2.5 py-1.5 text-xs text-slate-300 hover:border-indigo-500/50 hover:text-white"
            >
              <Webhook className="h-3.5 w-3.5 text-amber-400" />
              Webhook
            </button>
            <button
              type="button"
              onClick={() => onOpenLabTab("sandbox")}
              className="inline-flex items-center gap-1 rounded-lg border border-obsidian-700 bg-obsidian-800 px-2.5 py-1.5 text-xs text-slate-300 hover:border-indigo-500/50 hover:text-white"
            >
              <FlaskConical className="h-3.5 w-3.5 text-emerald-400" />
              Sandbox
            </button>
            <button
              type="button"
              onClick={() => onOpenLabTab("rca")}
              className="inline-flex items-center gap-1 rounded-lg border border-indigo-500/40 bg-indigo-500/15 px-2.5 py-1.5 text-xs font-medium text-indigo-200 hover:bg-indigo-500/25"
            >
              <FileCode2 className="h-3.5 w-3.5" />
              Generate RCA
            </button>
          </div>
        </form>
      </div>

      {!callData ? (
        <div className="rounded-xl border border-obsidian-700 bg-obsidian-900/60 p-10 text-center text-sm text-slate-400">
          {loading ? "Fetching call trace..." : "Select a ticket or enter a call ID (e.g. call_0001) to inspect."}
        </div>
      ) : (
        <>
          {/* Metadata + Latency KPI strip */}
          <div className="grid grid-cols-2 gap-3 md:grid-cols-6">
            <div className="rounded-xl border border-obsidian-700 bg-obsidian-900/80 p-3">
              <div className="text-[11px] uppercase tracking-wider text-slate-400">Client / Agent</div>
              <div className="mt-1 truncate text-xs font-semibold text-white">
                {callData.call.client_name}
              </div>
              <div className="mt-0.5 font-mono text-[11px] text-indigo-300">
                {callData.call.agent_version} ({callData.call.use_case})
              </div>
            </div>
            <div className="rounded-xl border border-obsidian-700 bg-obsidian-900/80 p-3">
              <div className="text-[11px] uppercase tracking-wider text-slate-400">Customer</div>
              <div className="mt-1 truncate text-xs font-semibold text-white">
                {callData.call.customer_name}
              </div>
              <div className="mt-0.5 font-mono text-[11px] text-slate-400">
                {callData.call.customer_phone}
              </div>
            </div>
            <div className="rounded-xl border border-obsidian-700 bg-obsidian-900/80 p-3">
              <div className="text-[11px] uppercase tracking-wider text-slate-400">Status / Hangup</div>
              <div className="mt-1 text-xs font-semibold text-white">
                {callData.call.status} ({callData.call.outcome})
              </div>
              <div className="mt-0.5 truncate font-mono text-[11px] text-amber-300">
                {callData.call.hangup_reason}
              </div>
            </div>
            <div className="rounded-xl border border-obsidian-700 bg-obsidian-900/80 p-3">
              <div className="text-[11px] uppercase tracking-wider text-slate-400">Avg ASR / LLM</div>
              <div className="mt-1 font-mono text-sm font-semibold text-sky-300">
                {callData.latency_summary.avg_asr_ms}ms / {callData.latency_summary.avg_llm_ms}ms
              </div>
              <div className="mt-0.5 font-mono text-[11px] text-slate-400">
                ASR: {callData.agent.asr_provider}
              </div>
            </div>
            <div className="rounded-xl border border-obsidian-700 bg-obsidian-900/80 p-3">
              <div className="text-[11px] uppercase tracking-wider text-slate-400">Max TTS Latency</div>
              <div
                className={`mt-1 font-mono text-sm font-semibold ${
                  callData.latency_summary.max_tts_ms > 3500 ? "text-rose-400" : "text-emerald-300"
                }`}
              >
                {callData.latency_summary.max_tts_ms} ms
              </div>
              <div className="mt-0.5 font-mono text-[11px] text-slate-400">
                Timeout: {callData.agent.tts_timeout_ms} ms
              </div>
            </div>
            <div className="rounded-xl border border-obsidian-700 bg-obsidian-900/80 p-3">
              <div className="text-[11px] uppercase tracking-wider text-slate-400">Webhooks / P95</div>
              <div className="mt-1 font-mono text-sm font-semibold text-white">
                {callData.webhooks.map((w) => `HTTP ${w.status_code}`).join(", ") || "None"}
              </div>
              <div className="mt-0.5 font-mono text-[11px] text-slate-400">
                P95 Turn: {callData.latency_summary.p95_turn_ms} ms
              </div>
            </div>
          </div>

          {/* Split Screen */}
          <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
            {/* Left Pane: Turn-by-Turn Transcript */}
            <div className="flex flex-col rounded-xl border border-obsidian-700 bg-obsidian-900/80">
              <div className="flex items-center justify-between border-b border-obsidian-700 px-4 py-3">
                <div className="flex items-center gap-2">
                  <Terminal className="h-4 w-4 text-indigo-400" />
                  <h3 className="text-sm font-semibold text-white">
                    Turn-by-Turn Transcript ({callData.turns.length} turns)
                  </h3>
                </div>
                <span className="font-mono text-[11px] text-slate-400">
                  lang={callData.call.language} | model={callData.agent.llm_model}
                </span>
              </div>

              <div className="max-h-[560px] space-y-3 overflow-y-auto p-4">
                {callData.turns.map((turn) => {
                  const hasError = Boolean(turn.error_code) || turn.tts_ms > 3500;
                  return (
                    <div
                      key={turn.id}
                      className={`rounded-lg border p-3.5 transition ${
                        hasError
                          ? "border-rose-500/60 bg-rose-950/20"
                          : "border-obsidian-700 bg-obsidian-950/70"
                      }`}
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <span className="font-mono text-xs text-slate-500">
                            #{turn.turn_index}
                          </span>
                          <span
                            className={`inline-flex items-center gap-1 rounded border px-2 py-0.5 text-xs font-medium capitalize ${
                              SPEAKER_BADGE[turn.speaker]
                            }`}
                          >
                            {turn.speaker === "agent" ? (
                              <Bot className="h-3 w-3" />
                            ) : (
                              <User className="h-3 w-3" />
                            )}
                            {turn.speaker}
                          </span>
                          <span className="rounded bg-obsidian-800 px-1.5 py-0.5 font-mono text-[11px] text-slate-300">
                            {turn.language_detected}
                          </span>
                          {turn.expected_intent && (
                            <span className="font-mono text-[11px] text-slate-500">
                              intent:{turn.expected_intent}
                            </span>
                          )}
                        </div>

                        {hasError && (
                          <span className="inline-flex items-center gap-1 rounded border border-rose-500/50 bg-rose-500/15 px-2 py-0.5 font-mono text-[11px] font-semibold text-rose-300">
                            <AlertOctagon className="h-3 w-3" />
                            {turn.error_code ?? "TTS_TIMEOUT_RISK"}
                          </span>
                        )}
                      </div>

                      <p className="mt-2 text-sm leading-relaxed text-slate-100">
                        {turn.transcript}
                      </p>

                      {turn.tool_name && (
                        <div className="mt-2.5 rounded border border-obsidian-700 bg-obsidian-900 p-2.5 font-mono text-[11px]">
                          <div className="text-amber-300">
                            tool_call: <span className="font-semibold">{turn.tool_name}</span>
                          </div>
                          {turn.tool_args && (
                            <div className="mt-1 text-slate-300">
                              args: {JSON.stringify(turn.tool_args)}
                            </div>
                          )}
                          {turn.tool_result && (
                            <div
                              className={`mt-1 ${
                                turn.tool_result.ok === false ? "text-rose-300" : "text-emerald-300"
                              }`}
                            >
                              result: {JSON.stringify(turn.tool_result)}
                            </div>
                          )}
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>

            {/* Right Pane: Pipeline Latency Waterfall */}
            <div className="flex flex-col rounded-xl border border-obsidian-700 bg-obsidian-900/80">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-obsidian-700 px-4 py-3">
                <div className="flex items-center gap-2">
                  <Activity className="h-4 w-4 text-cyan-400" />
                  <h3 className="text-sm font-semibold text-white">
                    Pipeline Latency Waterfall
                  </h3>
                </div>
                <div className="flex flex-wrap items-center gap-2 text-[11px]">
                  <span className="inline-flex items-center gap-1 text-slate-300">
                    <span className="h-2 w-2 rounded-sm bg-slate-400" /> Telephony
                  </span>
                  <span className="inline-flex items-center gap-1 text-sky-300">
                    <span className="h-2 w-2 rounded-sm bg-sky-400" /> ASR
                  </span>
                  <span className="inline-flex items-center gap-1 text-indigo-300">
                    <span className="h-2 w-2 rounded-sm bg-indigo-400" /> LLM
                  </span>
                  <span className="inline-flex items-center gap-1 text-emerald-300">
                    <span className="h-2 w-2 rounded-sm bg-emerald-400" /> TTS (&gt;3500ms flagged)
                  </span>
                </div>
              </div>

              <div className="max-h-[560px] space-y-3 overflow-y-auto p-4">
                {callData.turns.map((turn) => {
                  const ttsViolation = turn.tts_ms > 3500;
                  const hasError = Boolean(turn.error_code) || ttsViolation;
                  const telPct = (turn.telephony_ms / maxTurnTotal) * 100;
                  const asrPct = (turn.asr_ms / maxTurnTotal) * 100;
                  const llmPct = (turn.llm_ms / maxTurnTotal) * 100;
                  const ttsPct = (turn.tts_ms / maxTurnTotal) * 100;

                  return (
                    <div
                      key={`${turn.id}-wf`}
                      className={`rounded-lg border p-3.5 ${
                        hasError
                          ? "border-rose-500/60 bg-rose-950/20"
                          : "border-obsidian-700 bg-obsidian-950/70"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <div className="flex items-center gap-2 font-mono text-xs">
                          <span className="font-semibold text-white">Turn #{turn.turn_index}</span>
                          <span className="text-slate-400">({turn.speaker})</span>
                          {ttsViolation && (
                            <span className="rounded border border-rose-500/50 bg-rose-500/20 px-1.5 py-0.5 text-[10px] font-semibold text-rose-300">
                              TTS &gt; 3500ms TIMEOUT
                            </span>
                          )}
                          {turn.error_code && !ttsViolation && (
                            <span className="rounded border border-amber-500/50 bg-amber-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-amber-300">
                              {turn.error_code}
                            </span>
                          )}
                        </div>
                        <span className="inline-flex items-center gap-1 font-mono text-xs text-slate-300">
                          <Clock className="h-3 w-3 text-slate-500" />
                          {turn.total_turn_ms} ms
                        </span>
                      </div>

                      {/* Waterfall bar */}
                      <div className="mt-2.5 flex h-4 w-full overflow-hidden rounded bg-obsidian-800">
                        {turn.telephony_ms > 0 && (
                          <div
                            style={{ width: `${Math.max(telPct, 1)}%` }}
                            title={`Telephony: ${turn.telephony_ms}ms`}
                            className="bg-slate-400"
                          />
                        )}
                        {turn.asr_ms > 0 && (
                          <div
                            style={{ width: `${Math.max(asrPct, 1.5)}%` }}
                            title={`ASR: ${turn.asr_ms}ms`}
                            className="bg-sky-400"
                          />
                        )}
                        {turn.llm_ms > 0 && (
                          <div
                            style={{ width: `${Math.max(llmPct, 1.5)}%` }}
                            title={`LLM: ${turn.llm_ms}ms`}
                            className="bg-indigo-400"
                          />
                        )}
                        {turn.tts_ms > 0 && (
                          <div
                            style={{ width: `${Math.max(ttsPct, 1.5)}%` }}
                            title={`TTS: ${turn.tts_ms}ms`}
                            className={ttsViolation ? "bg-rose-500" : "bg-emerald-400"}
                          />
                        )}
                      </div>

                      {/* Numeric breakdown */}
                      <div className="mt-2 grid grid-cols-4 gap-2 font-mono text-[11px]">
                        <div className="rounded bg-obsidian-900 px-2 py-1 text-slate-300">
                          tel: <span className="text-white">{turn.telephony_ms}ms</span>
                        </div>
                        <div className="rounded bg-obsidian-900 px-2 py-1 text-sky-300">
                          asr: <span className="text-white">{turn.asr_ms}ms</span>
                        </div>
                        <div className="rounded bg-obsidian-900 px-2 py-1 text-indigo-300">
                          llm: <span className="text-white">{turn.llm_ms}ms</span>
                        </div>
                        <div
                          className={`rounded px-2 py-1 ${
                            ttsViolation
                              ? "bg-rose-500/20 font-semibold text-rose-300"
                              : "bg-obsidian-900 text-emerald-300"
                          }`}
                        >
                          tts: <span>{turn.tts_ms}ms</span>
                        </div>
                      </div>

                      <div className="mt-2 truncate font-mono text-[11px] text-slate-400" title={turn.log_line}>
                        {turn.log_line}
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
