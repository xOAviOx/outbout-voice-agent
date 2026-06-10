"use client";

import { motion } from "framer-motion";

import type { Lead } from "@/lib/types";
import { cn, isDialable, timeAgo } from "@/lib/utils";

import { ScoreChip } from "./score-chip";
import { StatusBadge } from "./status-badge";

interface Props {
  leads: Lead[];
  onSelect: (lead: Lead) => void;
  onCall: (lead: Lead) => void;
  pendingCallIds: Set<string>;
}

export function LeadsTable({ leads, onSelect, onCall, pendingCallIds }: Props) {
  if (leads.length === 0) {
    return (
      <div className="rounded-2xl border border-dashed border-border-strong bg-surface/40 py-20 text-center">
        <p className="text-sm text-muted">No leads yet.</p>
        <p className="mt-1 text-xs text-faint">Add a lead to place your first call.</p>
      </div>
    );
  }

  return (
    <div className="overflow-hidden rounded-2xl border border-border bg-surface/60 backdrop-blur">
      <table className="w-full text-left text-sm">
        <thead>
          <tr className="border-b border-border text-xs uppercase tracking-wider text-faint">
            <th className="px-5 py-3 font-medium">Lead</th>
            <th className="px-5 py-3 font-medium">Status</th>
            <th className="px-5 py-3 font-medium">Score</th>
            <th className="px-5 py-3 font-medium">Intent</th>
            <th className="px-5 py-3 font-medium">Timeline</th>
            <th className="px-5 py-3 font-medium">Updated</th>
            <th className="px-5 py-3" />
          </tr>
        </thead>
        <tbody>
          {leads.map((lead) => {
            const calling = lead.call_status === "calling" || pendingCallIds.has(lead.id);
            return (
              <motion.tr
                key={lead.id}
                layout
                onClick={() => onSelect(lead)}
                className="group cursor-pointer border-b border-border/60 transition-colors last:border-0 hover:bg-surface-2/60"
              >
                <td className="px-5 py-3.5">
                  <div className="font-medium text-ink">{lead.name ?? "Unknown"}</div>
                  <div className="font-mono text-xs text-faint">{lead.phone}</div>
                </td>
                <td className="px-5 py-3.5">
                  <StatusBadge status={lead.call_status} />
                </td>
                <td className="px-5 py-3.5">
                  <ScoreChip score={lead.score} />
                </td>
                <td className="px-5 py-3.5 text-muted">{lead.intent ?? "—"}</td>
                <td className="px-5 py-3.5 text-muted">{lead.timeline ?? "—"}</td>
                <td className="px-5 py-3.5 text-xs text-faint">{timeAgo(lead.updated_at)}</td>
                <td className="px-5 py-3.5 text-right">
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      onCall(lead);
                    }}
                    disabled={!isDialable(lead.call_status) || calling}
                    className={cn(
                      "inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition",
                      calling
                        ? "cursor-default bg-accent-soft text-accent"
                        : "bg-surface-2 text-ink opacity-0 ring-1 ring-border-strong hover:bg-accent hover:text-white group-hover:opacity-100"
                    )}
                  >
                    {calling ? (
                      "Calling…"
                    ) : (
                      <>
                        <svg width="13" height="13" viewBox="0 0 24 24" fill="currentColor">
                          <path d="M6.6 10.8c1.4 2.8 3.8 5.1 6.6 6.6l2.2-2.2c.3-.3.7-.4 1-.2 1.1.4 2.3.6 3.6.6.6 0 1 .4 1 1V20c0 .6-.4 1-1 1A17 17 0 0 1 3 4c0-.6.5-1 1-1h3.5c.6 0 1 .4 1 1 0 1.2.2 2.4.6 3.5.1.4 0 .8-.3 1l-2.2 2.3z" />
                        </svg>
                        Call now
                      </>
                    )}
                  </button>
                </td>
              </motion.tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
