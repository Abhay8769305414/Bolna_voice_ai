"use client";

import React from "react";
import { AlertTriangle, ArrowUpRight, RefreshCw, Search, Ticket } from "lucide-react";
import type { Priority, TicketItem, TicketStatus } from "@/lib/types";

interface TicketQueueViewProps {
  tickets: TicketItem[];
  total: number;
  loading: boolean;
  priorityFilter: Priority | "";
  statusFilter: TicketStatus | "";
  searchQuery: string;
  selectedTicketId: string | null;
  onPriorityChange: (p: Priority | "") => void;
  onStatusChange: (s: TicketStatus | "") => void;
  onSearchChange: (q: string) => void;
  onRefresh: () => void;
  onSelectTicket: (ticket: TicketItem) => void;
}

const PRIORITY_STYLES: Record<Priority, string> = {
  P0: "bg-rose-500/15 text-rose-300 border-rose-500/40",
  P1: "bg-amber-500/15 text-amber-300 border-amber-500/40",
  P2: "bg-sky-500/15 text-sky-300 border-sky-500/40",
  P3: "bg-slate-500/15 text-slate-300 border-slate-500/40",
};

const STATUS_STYLES: Record<TicketStatus, string> = {
  open: "bg-rose-500/10 text-rose-300 border-rose-500/30",
  investigating: "bg-amber-500/10 text-amber-300 border-amber-500/30",
  escalated: "bg-purple-500/10 text-purple-300 border-purple-500/30",
  resolved: "bg-emerald-500/10 text-emerald-300 border-emerald-500/30",
};

const PRIORITIES: Array<Priority | ""> = ["", "P0", "P1", "P2", "P3"];
const STATUSES: Array<TicketStatus | ""> = ["", "open", "investigating", "escalated", "resolved"];

export function TicketQueueView({
  tickets,
  total,
  loading,
  priorityFilter,
  statusFilter,
  searchQuery,
  selectedTicketId,
  onPriorityChange,
  onStatusChange,
  onSearchChange,
  onRefresh,
  onSelectTicket,
}: TicketQueueViewProps) {
  return (
    <div className="space-y-4">
      <div className="flex flex-col gap-3 rounded-xl border border-obsidian-700 bg-obsidian-900/90 p-4 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <div className="flex items-center gap-2">
            <Ticket className="h-5 w-5 text-indigo-400" />
            <h2 className="text-lg font-semibold text-white">Ticket Triage Queue</h2>
            <span className="rounded-full border border-obsidian-700 bg-obsidian-800 px-2.5 py-0.5 font-mono text-xs text-slate-300">
              {total} tickets
            </span>
          </div>
          <p className="mt-1 text-xs text-slate-400">
            Click any enterprise support ticket to jump straight into its linked Voice AI call trace.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="relative">
            <Search className="pointer-events-none absolute left-2.5 top-2.5 h-3.5 w-3.5 text-slate-500" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => onSearchChange(e.target.value)}
              placeholder="Search client, subject, ID..."
              className="w-56 rounded-lg border border-obsidian-700 bg-obsidian-950 py-1.5 pl-8 pr-3 text-xs text-slate-200 placeholder-slate-500 focus:border-indigo-500 focus:outline-none"
            />
          </div>

          <button
            type="button"
            onClick={onRefresh}
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded-lg border border-obsidian-700 bg-obsidian-800 px-3 py-1.5 text-xs font-medium text-slate-200 hover:border-indigo-500/60 hover:bg-obsidian-700 disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </button>
        </div>
      </div>

      {/* Filters bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-obsidian-700/80 bg-obsidian-900/60 px-4 py-3">
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="mr-1 text-xs font-medium uppercase tracking-wider text-slate-400">
            Priority:
          </span>
          {PRIORITIES.map((p) => {
            const active = priorityFilter === p;
            return (
              <button
                key={p || "ALL_P"}
                type="button"
                onClick={() => onPriorityChange(p)}
                className={`rounded-md border px-2.5 py-1 font-mono text-xs transition ${
                  active
                    ? "border-indigo-500 bg-indigo-500/20 text-indigo-200"
                    : "border-obsidian-700 bg-obsidian-950 text-slate-400 hover:text-slate-200"
                }`}
              >
                {p || "ALL"}
              </button>
            );
          })}
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          <span className="mr-1 text-xs font-medium uppercase tracking-wider text-slate-400">
            Status:
          </span>
          {STATUSES.map((s) => {
            const active = statusFilter === s;
            return (
              <button
                key={s || "ALL_S"}
                type="button"
                onClick={() => onStatusChange(s)}
                className={`rounded-md border px-2.5 py-1 text-xs capitalize transition ${
                  active
                    ? "border-indigo-500 bg-indigo-500/20 text-indigo-200"
                    : "border-obsidian-700 bg-obsidian-950 text-slate-400 hover:text-slate-200"
                }`}
              >
                {s || "All"}
              </button>
            );
          })}
        </div>
      </div>

      {/* Ticket list */}
      <div className="space-y-2.5">
        {loading && tickets.length === 0 ? (
          <div className="rounded-xl border border-obsidian-700 bg-obsidian-900/60 p-8 text-center text-sm text-slate-400">
            Loading support tickets...
          </div>
        ) : tickets.length === 0 ? (
          <div className="rounded-xl border border-obsidian-700 bg-obsidian-900/60 p-8 text-center text-sm text-slate-400">
            No tickets match the selected priority/status filters.
          </div>
        ) : (
          tickets.map((t) => {
            const isSelected = selectedTicketId === t.id;
            return (
              <button
                key={t.id}
                type="button"
                onClick={() => onSelectTicket(t)}
                className={`group w-full rounded-xl border p-4 text-left transition ${
                  isSelected
                    ? "border-indigo-500/80 bg-indigo-950/30 shadow-lg shadow-indigo-950/20"
                    : "border-obsidian-700 bg-obsidian-900/80 hover:border-indigo-500/50 hover:bg-obsidian-850"
                }`}
              >
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-xs font-semibold text-indigo-300">
                      {t.id}
                    </span>
                    <span
                      className={`rounded border px-2 py-0.5 font-mono text-xs font-semibold ${
                        PRIORITY_STYLES[t.priority]
                      }`}
                    >
                      {t.priority}
                    </span>
                    <span
                      className={`rounded border px-2 py-0.5 text-xs capitalize ${
                        STATUS_STYLES[t.status]
                      }`}
                    >
                      {t.status}
                    </span>
                    <span className="rounded bg-obsidian-800 px-2 py-0.5 text-xs text-slate-300">
                      {t.client_name}
                    </span>
                    {t.call_id && (
                      <span className="inline-flex items-center gap-1 rounded border border-cyan-500/30 bg-cyan-500/10 px-2 py-0.5 font-mono text-xs text-cyan-300">
                        {t.call_id}
                      </span>
                    )}
                  </div>

                  <div className="flex items-center gap-2 text-xs text-slate-400">
                    <span className="font-mono">{t.reported_at.replace("+05:30", " IST")}</span>
                    <ArrowUpRight className="h-4 w-4 text-slate-500 transition group-hover:translate-x-0.5 group-hover:-translate-y-0.5 group-hover:text-indigo-400" />
                  </div>
                </div>

                <h3 className="mt-2 text-sm font-semibold text-white group-hover:text-indigo-200">
                  {t.subject}
                </h3>
                <p className="mt-1 text-xs leading-relaxed text-slate-400">{t.description}</p>

                {t.rca_summary && (
                  <div className="mt-2.5 flex items-start gap-2 rounded-lg border border-emerald-500/20 bg-emerald-500/5 px-3 py-2 text-xs text-emerald-300">
                    <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                    <span>{t.rca_summary}</span>
                  </div>
                )}
              </button>
            );
          })
        )}
      </div>
    </div>
  );
}
