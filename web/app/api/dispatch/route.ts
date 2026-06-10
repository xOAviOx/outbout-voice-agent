import { NextResponse } from "next/server";

import { dispatchOutboundCall, roomNameForLead } from "@/lib/livekit";
import { createServiceSupabase } from "@/lib/supabase/server";

export const dynamic = "force-dynamic";

/*
  POST /api/dispatch  { leadId }

  1. Look up the lead (service key).
  2. Mark it "calling" + attach a fresh room name.
  3. Create a LiveKit agent dispatch into that room with the lead as metadata.
     The Python worker then dials the lead over the SIP trunk.

  If the dispatch fails we roll the status back to "failed" so the UI doesn't
  get stuck showing "calling" forever.
*/
export async function POST(req: Request) {
  let body: { leadId?: string };
  try {
    body = await req.json();
  } catch {
    return NextResponse.json({ error: "Invalid JSON body" }, { status: 400 });
  }

  const leadId = body.leadId;
  if (!leadId) {
    return NextResponse.json({ error: "leadId is required" }, { status: 400 });
  }

  const supabase = createServiceSupabase();

  const { data: lead, error: fetchErr } = await supabase
    .from("leads")
    .select("id, phone, name, call_status")
    .eq("id", leadId)
    .single();

  if (fetchErr || !lead) {
    return NextResponse.json({ error: "Lead not found" }, { status: 404 });
  }
  if (lead.call_status === "calling") {
    return NextResponse.json({ error: "Lead is already being called" }, { status: 409 });
  }

  const roomName = roomNameForLead(lead.id);

  // Optimistically flip to "calling" so the dashboard reflects the dial instantly.
  await supabase
    .from("leads")
    .update({ call_status: "calling", room_name: roomName })
    .eq("id", lead.id);

  try {
    const dispatchId = await dispatchOutboundCall({
      leadId: lead.id,
      phone: lead.phone,
      name: lead.name,
      roomName,
    });
    return NextResponse.json({ ok: true, dispatchId, roomName });
  } catch (e) {
    const message = e instanceof Error ? e.message : "Dispatch failed";
    await supabase
      .from("leads")
      .update({ call_status: "failed" })
      .eq("id", lead.id);
    return NextResponse.json({ error: message }, { status: 502 });
  }
}
