"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { createBrowserSupabase } from "@/lib/supabase/client";
import type { Lead } from "@/lib/types";

import { AddLeadForm } from "./add-lead-form";
import { CampaignBar } from "./campaign-bar";
import { LeadDrawer } from "./lead-drawer";
import { LeadsTable } from "./leads-table";

function Stat({ label, value, accent }: { label: string; value: number | string; accent?: string }) {
  return (
    <div className="rounded-xl border border-border bg-surface/60 px-4 py-3 backdrop-blur">
      <div className="text-xs text-faint">{label}</div>
      <div className={`mt-1 text-2xl font-semibold ${accent ?? "text-ink"}`}>{value}</div>
    </div>
  );
}

export function Dashboard({
  initialLeads,
  configError,
}: {
  initialLeads: Lead[];
  configError: string | null;
}) {
  const [leads, setLeads] = useState<Lead[]>(initialLeads);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [pendingCallIds, setPendingCallIds] = useState<Set<string>>(new Set());
  const [toast, setToast] = useState<string | null>(null);

  const [campaignRunning, setCampaignRunning] = useState(false);
  const [maxConcurrent, setMaxConcurrent] = useState(3);
  const campaignRef = useRef(false);

  // Refs so the campaign loop reads fresh values without re-creating itself.
  const leadsRef = useRef(leads);
  const liveCallCountRef = useRef(0);

  // ---- Supabase realtime: keep the table live as calls progress ----
  useEffect(() => {
    if (configError) return;
    let supabase;
    try {
      supabase = createBrowserSupabase();
    } catch {
      return;
    }
    const channel = supabase
      .channel("leads-changes")
      .on(
        "postgres_changes",
        { event: "*", schema: "public", table: "leads" },
        (payload) => {
          setLeads((prev) => {
            if (payload.eventType === "INSERT") {
              const row = payload.new as Lead;
              if (prev.some((l) => l.id === row.id)) return prev;
              return [row, ...prev];
            }
            if (payload.eventType === "UPDATE") {
              const row = payload.new as Lead;
              return prev.map((l) => (l.id === row.id ? row : l));
            }
            if (payload.eventType === "DELETE") {
              const old = payload.old as Lead;
              return prev.filter((l) => l.id !== old.id);
            }
            return prev;
          });
        }
      )
      .subscribe();

    return () => {
      supabase.removeChannel(channel);
    };
  }, [configError]);

  useEffect(() => {
    if (!toast) return;
    const t = setTimeout(() => setToast(null), 3500);
    return () => clearTimeout(t);
  }, [toast]);

  const selectedLead = useMemo(
    () => leads.find((l) => l.id === selectedId) ?? null,
    [leads, selectedId]
  );

  const callingCount = useMemo(
    () => leads.filter((l) => l.call_status === "calling").length,
    [leads]
  );
  const pendingLeads = useMemo(
    () => leads.filter((l) => l.call_status === "pending" || l.call_status === "no_answer"),
    [leads]
  );
  const qualifiedCount = useMemo(() => leads.filter((l) => l.qualified).length, [leads]);

  const dispatchCall = useCallback(
    async (lead: Lead): Promise<boolean> => {
      setPendingCallIds((s) => new Set(s).add(lead.id));
      try {
        const res = await fetch("/api/dispatch", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ leadId: lead.id }),
        });
        const json = await res.json();
        if (!res.ok) throw new Error(json.error ?? "Dispatch failed");
        setToast(`Calling ${lead.name ?? lead.phone}…`);
        return true;
      } catch (e) {
        setToast(e instanceof Error ? e.message : "Dispatch failed");
        return false;
      } finally {
        setPendingCallIds((s) => {
          const next = new Set(s);
          next.delete(lead.id);
          return next;
        });
      }
    },
    []
  );

  // ---- Campaign runner: dial pending leads with concurrency control ----
  const runCampaign = useCallback(async () => {
    if (campaignRef.current) return;
    campaignRef.current = true;
    setCampaignRunning(true);

    // Snapshot the queue at start; statuses flow back via realtime.
    const queue = leads
      .filter((l) => l.call_status === "pending")
      .map((l) => l.id);

    let i = 0;
    while (i < queue.length && campaignRef.current) {
      // Throttle: never exceed the configured number of live calls. The count
      // updates via Supabase realtime, so we re-read it from the ref each tick.
      if (liveCallCountRef.current >= maxConcurrent) {
        await new Promise((r) => setTimeout(r, 1500));
        continue;
      }
      const id = queue[i++];
      const lead = leadsRef.current.find((l) => l.id === id);
      if (lead && lead.call_status === "pending") {
        await dispatchCall(lead);
        await new Promise((r) => setTimeout(r, 800));
      }
    }

    campaignRef.current = false;
    setCampaignRunning(false);
  }, [leads, maxConcurrent, dispatchCall]);

  const stopCampaign = useCallback(() => {
    campaignRef.current = false;
    setCampaignRunning(false);
  }, []);

  useEffect(() => {
    leadsRef.current = leads;
    liveCallCountRef.current = leads.filter((l) => l.call_status === "calling").length;
  }, [leads]);

  return (
    <main className="mx-auto max-w-6xl px-6 py-10">
      <header className="mb-8 flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="flex items-center gap-2.5">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-accent/15 ring-1 ring-inset ring-accent/30">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="text-accent">
                <path d="M3 5a2 2 0 0 1 2-2h2.5a1 1 0 0 1 1 .8l.8 4a1 1 0 0 1-.3.9L7.6 11a14 14 0 0 0 5.4 5.4l1.3-1.4a1 1 0 0 1 .9-.3l4 .8a1 1 0 0 1 .8 1V19a2 2 0 0 1-2 2A16 16 0 0 1 3 5Z" strokeLinejoin="round" />
              </svg>
            </span>
            <h1 className="text-xl font-semibold tracking-tight text-ink">Outbound Caller</h1>
          </div>
          <p className="mt-1.5 text-sm text-muted">
            Real-estate lead qualification — live voice agent.
          </p>
        </div>
        <AddLeadForm onCreated={(lead) => setLeads((prev) => [lead, ...prev])} />
      </header>

      {configError && (
        <div className="mb-6 rounded-xl border border-hot/30 bg-hot/10 px-4 py-3 text-sm text-hot">
          <strong className="font-semibold">Supabase not configured.</strong> {configError}
          <span className="text-muted"> — copy web/.env.example to web/.env.local and fill it in.</span>
        </div>
      )}

      <section className="mb-6 grid grid-cols-2 gap-3 sm:grid-cols-4">
        <Stat label="Total leads" value={leads.length} />
        <Stat label="On call" value={callingCount} accent="text-accent" />
        <Stat label="Qualified" value={qualifiedCount} accent="text-success" />
        <Stat label="Pending" value={pendingLeads.length} accent="text-muted" />
      </section>

      <div className="mb-4">
        <CampaignBar
          pendingCount={pendingLeads.filter((l) => l.call_status === "pending").length}
          callingCount={callingCount}
          running={campaignRunning}
          maxConcurrent={maxConcurrent}
          onMaxConcurrentChange={setMaxConcurrent}
          onRun={runCampaign}
          onStop={stopCampaign}
        />
      </div>

      <LeadsTable
        leads={leads}
        onSelect={(l) => setSelectedId(l.id)}
        onCall={dispatchCall}
        pendingCallIds={pendingCallIds}
      />

      <LeadDrawer
        lead={selectedLead}
        onClose={() => setSelectedId(null)}
        onCall={dispatchCall}
        calling={selectedLead ? pendingCallIds.has(selectedLead.id) : false}
      />

      {toast && (
        <div className="fixed bottom-6 left-1/2 z-50 -translate-x-1/2 rounded-lg border border-border-strong bg-surface px-4 py-2.5 text-sm text-ink shadow-2xl">
          {toast}
        </div>
      )}
    </main>
  );
}
