"use client";

import { AnimatePresence, motion } from "framer-motion";

import type { Lead } from "@/lib/types";
import { isDialable } from "@/lib/utils";

import { ScoreChip } from "./score-chip";
import { StatusBadge } from "./status-badge";

function Field({ label, value }: { label: string; value: string | null | undefined }) {
  return (
    <div className="rounded-lg border border-border bg-surface-2/60 px-3 py-2.5">
      <div className="text-[11px] uppercase tracking-wider text-faint">{label}</div>
      <div className="mt-0.5 text-sm text-ink">{value && value.length ? value : "—"}</div>
    </div>
  );
}

interface Props {
  lead: Lead | null;
  onClose: () => void;
  onCall: (lead: Lead) => void;
  calling: boolean;
}

export function LeadDrawer({ lead, onClose, onCall, calling }: Props) {
  return (
    <AnimatePresence>
      {lead && (
        <>
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={onClose}
            className="fixed inset-0 z-40 bg-black/50 backdrop-blur-sm"
          />
          <motion.aside
            initial={{ x: "100%" }}
            animate={{ x: 0 }}
            exit={{ x: "100%" }}
            transition={{ type: "spring", stiffness: 320, damping: 34 }}
            className="fixed right-0 top-0 z-50 flex h-full w-full max-w-md flex-col border-l border-border-strong bg-surface shadow-2xl"
          >
            <header className="flex items-start justify-between border-b border-border px-6 py-5">
              <div>
                <h2 className="text-lg font-semibold text-ink">{lead.name ?? "Unknown lead"}</h2>
                <p className="font-mono text-sm text-faint">{lead.phone}</p>
                <div className="mt-3 flex items-center gap-2">
                  <StatusBadge status={lead.call_status} />
                  <ScoreChip score={lead.score} />
                  {lead.qualified && (
                    <span className="rounded-md bg-success/10 px-2 py-0.5 text-xs font-medium text-success ring-1 ring-inset ring-success/30">
                      Qualified
                    </span>
                  )}
                </div>
              </div>
              <button
                onClick={onClose}
                className="rounded-lg p-1.5 text-muted transition hover:bg-surface-2 hover:text-ink"
                aria-label="Close"
              >
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <path d="M18 6 6 18M6 6l12 12" strokeLinecap="round" />
                </svg>
              </button>
            </header>

            <div className="flex-1 space-y-6 overflow-y-auto px-6 py-5">
              {lead.summary && (
                <section>
                  <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-faint">
                    Summary for the agent
                  </h3>
                  <p className="rounded-lg border border-accent/20 bg-accent-soft/40 px-3 py-3 text-sm leading-relaxed text-ink">
                    {lead.summary}
                  </p>
                </section>
              )}

              <section>
                <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-faint">
                  Captured details
                </h3>
                <div className="grid grid-cols-2 gap-2">
                  <Field label="Intent" value={lead.intent} />
                  <Field label="Property type" value={lead.property_type} />
                  <Field label="Budget" value={lead.budget} />
                  <Field label="Location" value={lead.location} />
                  <Field label="Timeline" value={lead.timeline} />
                  <Field label="Financing" value={lead.financing} />
                  <Field label="Callback time" value={lead.callback_time} />
                  <Field label="Consent" value={lead.consent ? "Yes" : "No"} />
                </div>
              </section>

              <section>
                <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-faint">
                  Transcript
                </h3>
                {lead.transcript ? (
                  <pre className="max-h-80 overflow-y-auto whitespace-pre-wrap rounded-lg border border-border bg-canvas px-3 py-3 text-xs leading-relaxed text-muted">
                    {lead.transcript}
                  </pre>
                ) : (
                  <p className="text-sm text-faint">No transcript yet.</p>
                )}
              </section>
            </div>

            <footer className="border-t border-border px-6 py-4">
              <button
                onClick={() => onCall(lead)}
                disabled={!isDialable(lead.call_status) || calling}
                className="w-full rounded-lg bg-accent py-2.5 text-sm font-medium text-white transition hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-50"
              >
                {calling || lead.call_status === "calling" ? "Call in progress…" : "Call now"}
              </button>
            </footer>
          </motion.aside>
        </>
      )}
    </AnimatePresence>
  );
}
