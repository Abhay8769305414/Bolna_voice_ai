"use client";

import React, { useState } from "react";
import { AlertCircle, Database, Pin, Play, Sparkles } from "lucide-react";
import { runSqlQuery } from "@/lib/api";
import type { SqlQueryResponse } from "@/lib/types";

interface SqlWorkbenchViewProps {
  pinnedEvidence: string[];
  onPinEvidence: (line: string) => void;
  onInspectCall: (callId: string) => void;
  onBackendError: (err: unknown) => void;
}

interface StarterQuery {
  id: string;
  label: string;
  hint: string;
  sql: string;
}

const STARTER_QUERIES: StarterQuery[] = [
  {
    id: "v24_regression",
    label: "Agent v2.4 systemic regression",
    hint: "GROUP BY agent_version to isolate version rollout failures",
    sql: `SELECT agent_version,
       COUNT(*) AS total_calls,
       SUM(CASE WHEN status IN ('failed', 'dropped') THEN 1 ELSE 0 END) AS bad_calls,
       ROUND(100.0 * SUM(CASE WHEN status IN ('failed', 'dropped') THEN 1 ELSE 0 END) / COUNT(*), 1) AS failure_pct
FROM calls
GROUP BY agent_version
ORDER BY failure_pct DESC;`,
  },
  {
    id: "ist_14_502",
    label: "IST hour 14 CRM 502 spike",
    hint: "Group webhook deliveries by IST hour and status_code",
    sql: `SELECT substr(created_at, 12, 2) AS ist_hour,
       status_code,
       COUNT(*) AS deliveries,
       ROUND(AVG(latency_ms), 0) AS avg_latency_ms
FROM webhook_events
GROUP BY ist_hour, status_code
HAVING status_code >= 400 OR ist_hour IN ('13', '14', '15')
ORDER BY ist_hour ASC, status_code ASC;`,
  },
  {
    id: "tts_drops",
    label: "TTS latency > 3500ms drops",
    hint: "Find call turns breaching the 3.5s telephony RTP timeout",
    sql: `SELECT c.id AS call_id,
       cl.name AS client_name,
       c.agent_version,
       ct.turn_index,
       ct.tts_ms,
       ct.telephony_ms,
       ct.error_code
FROM call_turns ct
JOIN calls c ON ct.call_id = c.id
JOIN clients cl ON c.client_id = cl.id
WHERE ct.tts_ms > 3500
ORDER BY ct.tts_ms DESC;`,
  },
  {
    id: "malformed_400",
    label: "Malformed HTTP 400 webhooks",
    hint: "Inspect HTTP 400 webhook payloads with unescaped customer_name characters",
    sql: `SELECT w.id AS webhook_id,
       w.call_id,
       c.customer_name,
       w.status_code,
       w.retries,
       w.payload_json
FROM webhook_events w
JOIN calls c ON w.call_id = c.id
WHERE w.status_code = 400
ORDER BY w.created_at DESC;`,
  },
  {
    id: "error_code_counts",
    label: "Failure count by error_code",
    hint: "Aggregate all non-null error codes across 540 calls",
    sql: `SELECT error_code,
       COUNT(*) AS affected_calls,
       GROUP_CONCAT(DISTINCT use_case) AS use_cases
FROM calls
WHERE error_code IS NOT NULL
GROUP BY error_code
ORDER BY affected_calls DESC;`,
  },
];

export function SqlWorkbenchView({
  pinnedEvidence,
  onPinEvidence,
  onInspectCall,
  onBackendError,
}: SqlWorkbenchViewProps) {
  const [sql, setSql] = useState(STARTER_QUERIES[0].sql);
  const [result, setResult] = useState<SqlQueryResponse | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [running, setRunning] = useState(false);

  const executeQuery = async (queryText: string) => {
    setRunning(true);
    setErrorMsg(null);
    try {
      const res = await runSqlQuery({ sql: queryText, limit: 200 });
      setResult(res);
    } catch (err) {
      const message = err instanceof Error ? err.message : "SQL execution failed";
      setErrorMsg(message);
      onBackendError(err);
    } finally {
      setRunning(false);
    }
  };

  const handlePinSummary = () => {
    if (!result || result.row_count === 0) return;
    const previewRows = result.rows
      .slice(0, 3)
      .map((r) => result.columns.map((c, idx) => `${c}=${String(r[idx])}`).join(", "))
      .join(" | ");
    onPinEvidence(`SQL (${result.row_count} rows, ${result.execution_ms}ms): ${previewRows}`);
  };

  const callIdColIdx = result
    ? result.columns.findIndex((c) => c === "call_id" || c === "id")
    : -1;

  return (
    <div className="space-y-4">
      {/* Header */}
      <div className="flex flex-col gap-3 rounded-xl border border-obsidian-700 bg-obsidian-900/90 p-4 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <div className="flex items-center gap-2">
            <Database className="h-5 w-5 text-emerald-400" />
            <h2 className="text-lg font-semibold text-white">SQL Hypothesis Workbench</h2>
            <span className="rounded border border-emerald-500/30 bg-emerald-500/10 px-2 py-0.5 font-mono text-xs text-emerald-300">
              READ-ONLY SQLITE (LIMIT 200)
            </span>
          </div>
          <p className="mt-1 text-xs text-slate-400">
            Test fleet-wide hypotheses across 540 calls and 2,076 turns. Mutations and PRAGMAs are blocked.
          </p>
        </div>

        {pinnedEvidence.length > 0 && (
          <div className="rounded-lg border border-indigo-500/30 bg-indigo-500/10 px-3 py-1.5 font-mono text-xs text-indigo-200">
            {pinnedEvidence.length} SQL evidence snippet{pinnedEvidence.length > 1 ? "s" : ""} pinned to RCA
          </div>
        )}
      </div>

      {/* 5 Starter Query Buttons */}
      <div className="rounded-xl border border-obsidian-700 bg-obsidian-900/70 p-4">
        <div className="mb-2.5 flex items-center gap-1.5 text-xs font-medium uppercase tracking-wider text-slate-400">
          <Sparkles className="h-3.5 w-3.5 text-amber-400" />
          One-Click Investigation Queries
        </div>
        <div className="flex flex-wrap gap-2">
          {STARTER_QUERIES.map((q) => (
            <button
              key={q.id}
              type="button"
              title={q.hint}
              onClick={() => {
                setSql(q.sql);
                void executeQuery(q.sql);
              }}
              className="rounded-lg border border-obsidian-700 bg-obsidian-950 px-3 py-1.5 text-xs font-medium text-slate-200 transition hover:border-emerald-500/50 hover:bg-obsidian-800 hover:text-emerald-200"
            >
              {q.label}
            </button>
          ))}
        </div>
      </div>

      {/* SQL Editor */}
      <div className="rounded-xl border border-obsidian-700 bg-obsidian-900/80 p-4">
        <textarea
          value={sql}
          onChange={(e) => setSql(e.target.value)}
          rows={6}
          spellCheck={false}
          className="w-full rounded-lg border border-obsidian-700 bg-obsidian-950 p-3 font-mono text-xs leading-relaxed text-emerald-200 focus:border-emerald-500 focus:outline-none"
        />

        <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => void executeQuery(sql)}
              disabled={running}
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-4 py-1.5 text-xs font-semibold text-white transition hover:bg-emerald-500 disabled:opacity-50"
            >
              <Play className="h-3.5 w-3.5" />
              {running ? "Executing..." : "Run Query"}
            </button>

            {result && result.row_count > 0 && (
              <button
                type="button"
                onClick={handlePinSummary}
                className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-500/40 bg-indigo-500/15 px-3 py-1.5 text-xs font-medium text-indigo-200 hover:bg-indigo-500/25"
              >
                <Pin className="h-3.5 w-3.5" />
                Pin Result to RCA
              </button>
            )}
          </div>

          {result && (
            <div className="flex items-center gap-3 font-mono text-xs text-slate-400">
              <span>
                rows: <strong className="text-white">{result.row_count}</strong>
                {result.truncated ? " (truncated at 200)" : ""}
              </span>
              <span>
                execution_ms: <strong className="text-emerald-300">{result.execution_ms} ms</strong>
              </span>
            </div>
          )}
        </div>

        {errorMsg && (
          <div className="mt-3 flex items-start gap-2 rounded-lg border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-300">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span className="font-mono">{errorMsg}</span>
          </div>
        )}
      </div>

      {/* Results Table */}
      {result && (
        <div className="overflow-hidden rounded-xl border border-obsidian-700 bg-obsidian-900/80">
          <div className="max-h-[420px] overflow-auto">
            <table className="w-full border-collapse text-left font-mono text-xs">
              <thead className="sticky top-0 bg-obsidian-850 text-slate-300">
                <tr>
                  {result.columns.map((col) => (
                    <th
                      key={col}
                      className="border-b border-obsidian-700 px-3 py-2.5 font-semibold"
                    >
                      {col}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-obsidian-800">
                {result.rows.length === 0 ? (
                  <tr>
                    <td
                      colSpan={Math.max(result.columns.length, 1)}
                      className="px-4 py-6 text-center text-slate-400"
                    >
                      Query returned 0 rows.
                    </td>
                  </tr>
                ) : (
                  result.rows.map((row, rIdx) => (
                    <tr key={rIdx} className="hover:bg-obsidian-850/70">
                      {row.map((cell, cIdx) => {
                        const text = cell === null ? "NULL" : String(cell);
                        const isClickableCall =
                          cIdx === callIdColIdx && text.startsWith("call_");
                        return (
                          <td
                            key={cIdx}
                            className="max-w-xs truncate px-3 py-2 text-slate-200"
                            title={text}
                          >
                            {isClickableCall ? (
                              <button
                                type="button"
                                onClick={() => onInspectCall(text)}
                                className="text-cyan-300 underline decoration-cyan-500/50 underline-offset-2 hover:text-cyan-200"
                              >
                                {text}
                              </button>
                            ) : (
                              <span className={cell === null ? "text-slate-500" : ""}>
                                {text}
                              </span>
                            )}
                          </td>
                        );
                      })}
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
