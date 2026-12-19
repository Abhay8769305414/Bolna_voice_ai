"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  Database,
  PhoneCall,
  Radio,
  RefreshCw,
  Ticket,
  Wrench,
} from "lucide-react";
import { CallInspectorView } from "@/components/CallInspectorView";
import { OpsLabView } from "@/components/OpsLabView";
import { SqlWorkbenchView } from "@/components/SqlWorkbenchView";
import { TicketQueueView } from "@/components/TicketQueueView";
import { API_BASE_URL, ApiError, fetchCallDetail, fetchTickets } from "@/lib/api";
import type {
  CallDetailResponse,
  Priority,
  TicketItem,
  TicketStatus,
} from "@/lib/types";

type NavView = "tickets" | "inspector" | "sql" | "opslab";
type LabSubTab = "webhook" | "sandbox" | "rca";

export default function VoiceTraceWorkbenchPage() {
  const [activeView, setActiveView] = useState<NavView>("tickets");
  const [labSubTab, setLabSubTab] = useState<LabSubTab>("webhook");

  // Backend health / offline error banner
  const [backendError, setBackendError] = useState<string | null>(null);

  // Ticket queue state
  const [tickets, setTickets] = useState<TicketItem[]>([]);
  const [ticketsTotal, setTicketsTotal] = useState(0);
  const [ticketsLoading, setTicketsLoading] = useState(false);
  const [priorityFilter, setPriorityFilter] = useState<Priority | "">("");
  const [statusFilter, setStatusFilter] = useState<TicketStatus | "">("");
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedTicketId, setSelectedTicketId] = useState<string | null>(null);

  // Call inspector state
  const [activeCallId, setActiveCallId] = useState("call_0001");
  const [callData, setCallData] = useState<CallDetailResponse | null>(null);
  const [callLoading, setCallLoading] = useState(false);

  // Shared SQL evidence pinned to RCA
  const [pinnedSqlEvidence, setPinnedSqlEvidence] = useState<string[]>([]);

  const handleError = useCallback((err: unknown) => {
    if (err instanceof ApiError && err.offline) {
      setBackendError(err.message);
    } else if (err instanceof Error) {
      setBackendError(err.message);
    } else {
      setBackendError(`Unable to communicate with backend at ${API_BASE_URL}`);
    }
  }, []);

  const loadTickets = useCallback(async () => {
    setTicketsLoading(true);
    try {
      const res = await fetchTickets({
        priority: priorityFilter,
        status: statusFilter,
        search: searchQuery,
      });
      setTickets(res.tickets);
      setTicketsTotal(res.total);
      setBackendError(null);
    } catch (err) {
      handleError(err);
    } finally {
      setTicketsLoading(false);
    }
  }, [priorityFilter, statusFilter, searchQuery, handleError]);

  const loadCall = useCallback(
    async (callId: string) => {
      setCallLoading(true);
      setActiveCallId(callId);
      try {
        const res = await fetchCallDetail(callId);
        setCallData(res);
        setBackendError(null);
      } catch (err) {
        handleError(err);
      } finally {
        setCallLoading(false);
      }
    },
    [handleError]
  );

  useEffect(() => {
    void loadTickets();
  }, [loadTickets]);

  useEffect(() => {
    void loadCall("call_0001");
  }, [loadCall]);

  const handleSelectTicket = (ticket: TicketItem) => {
    setSelectedTicketId(ticket.id);
    if (ticket.call_id) {
      void loadCall(ticket.call_id);
      setActiveView("inspector");
    }
  };

  const handleInspectFromSql = (callId: string) => {
    void loadCall(callId);
    setActiveView("inspector");
  };

  const handleOpenLabTab = (tab: LabSubTab) => {
    setLabSubTab(tab);
    setActiveView("opslab");
  };

  const navItems: Array<{
    id: NavView;
    label: string;
    sublabel: string;
    icon: React.ReactNode;
  }> = [
    {
      id: "tickets",
      label: "Ticket Triage Queue",
      sublabel: `${ticketsTotal} active`,
      icon: <Ticket className="h-4 w-4" />,
    },
    {
      id: "inspector",
      label: "Call Inspector",
      sublabel: activeCallId,
      icon: <PhoneCall className="h-4 w-4" />,
    },
    {
      id: "sql",
      label: "SQL Workbench",
      sublabel: "Read-only SQLite",
      icon: <Database className="h-4 w-4" />,
    },
    {
      id: "opslab",
      label: "Replay, Sandbox & RCA",
      sublabel: labSubTab.toUpperCase(),
      icon: <Wrench className="h-4 w-4" />,
    },
  ];

  return (
    <div className="flex min-h-screen flex-col bg-obsidian-950 lg:flex-row">
      {/* Sidebar */}
      <aside className="w-full shrink-0 border-b border-obsidian-700 bg-obsidian-900/95 p-4 lg:w-72 lg:border-b-0 lg:border-r">
        <div className="flex items-center gap-2.5 border-b border-obsidian-700 pb-4">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-600/20 text-indigo-400 ring-1 ring-indigo-500/40">
            <Radio className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-sm font-bold tracking-tight text-white">VoiceTrace RCA</h1>
            <p className="text-[11px] text-slate-400">Bolna Voice AI Analyst Workbench</p>
          </div>
        </div>

        <nav className="mt-4 grid grid-cols-2 gap-2 lg:grid-cols-1">
          {navItems.map((item) => {
            const active = activeView === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => setActiveView(item.id)}
                className={`flex items-center justify-between rounded-xl border px-3 py-2.5 text-left transition ${
                  active
                    ? "border-indigo-500/70 bg-indigo-600/15 text-white"
                    : "border-transparent bg-obsidian-950/60 text-slate-400 hover:border-obsidian-700 hover:text-slate-200"
                }`}
              >
                <div className="flex items-center gap-2.5">
                  <span className={active ? "text-indigo-400" : "text-slate-500"}>
                    {item.icon}
                  </span>
                  <div>
                    <div className="text-xs font-semibold">{item.label}</div>
                    <div className="font-mono text-[10px] text-slate-500">{item.sublabel}</div>
                  </div>
                </div>
              </button>
            );
          })}
        </nav>

        {/* Active investigation context */}
        <div className="mt-6 hidden rounded-xl border border-obsidian-700 bg-obsidian-950/80 p-3.5 text-xs lg:block">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
            Active Context
          </div>
          <div className="mt-2 space-y-1.5 font-mono text-[11px]">
            <div className="flex justify-between">
              <span className="text-slate-500">Ticket:</span>
              <span className="text-indigo-300">{selectedTicketId ?? "none"}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-500">Call:</span>
              <span className="text-cyan-300">{activeCallId}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-500">API:</span>
              <span className={backendError ? "text-rose-400" : "text-emerald-400"}>
                {backendError ? "offline" : "127.0.0.1:8000"}
              </span>
            </div>
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <main className="flex-1 p-4 lg:p-6">
        {backendError && (
          <div className="mb-4 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-rose-500/50 bg-rose-950/40 px-4 py-3 text-xs text-rose-200">
            <div className="flex items-center gap-2.5">
              <AlertTriangle className="h-4 w-4 shrink-0 text-rose-400" />
              <div>
                <strong className="font-semibold">Backend Connection Error:</strong>{" "}
                {backendError}
              </div>
            </div>
            <button
              type="button"
              onClick={() => {
                void loadTickets();
                void loadCall(activeCallId);
              }}
              className="inline-flex items-center gap-1.5 rounded-lg border border-rose-400/40 bg-rose-500/20 px-3 py-1 font-medium text-rose-100 hover:bg-rose-500/30"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              Retry Connection
            </button>
          </div>
        )}

        {activeView === "tickets" && (
          <TicketQueueView
            tickets={tickets}
            total={ticketsTotal}
            loading={ticketsLoading}
            priorityFilter={priorityFilter}
            statusFilter={statusFilter}
            searchQuery={searchQuery}
            selectedTicketId={selectedTicketId}
            onPriorityChange={setPriorityFilter}
            onStatusChange={setStatusFilter}
            onSearchChange={setSearchQuery}
            onRefresh={() => void loadTickets()}
            onSelectTicket={handleSelectTicket}
          />
        )}

        {activeView === "inspector" && (
          <CallInspectorView
            callData={callData}
            loading={callLoading}
            activeCallId={activeCallId}
            onLoadCall={(id) => void loadCall(id)}
            onOpenLabTab={handleOpenLabTab}
          />
        )}

        {activeView === "sql" && (
          <SqlWorkbenchView
            pinnedEvidence={pinnedSqlEvidence}
            onPinEvidence={(line) =>
              setPinnedSqlEvidence((prev) =>
                prev.includes(line) ? prev : [...prev, line]
              )
            }
            onInspectCall={handleInspectFromSql}
            onBackendError={handleError}
          />
        )}

        {activeView === "opslab" && (
          <OpsLabView
            activeSubTab={labSubTab}
            onSubTabChange={setLabSubTab}
            callData={callData}
            selectedTicketId={selectedTicketId}
            pinnedSqlEvidence={pinnedSqlEvidence}
            onBackendError={handleError}
          />
        )}
      </main>
    </div>
  );
}
