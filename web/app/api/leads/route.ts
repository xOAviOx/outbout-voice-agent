import { NextResponse } from "next/server";

import { createServiceSupabase } from "@/lib/supabase/server";

export const dynamic = "force-dynamic";

// Basic E.164-ish check. Telephony providers want +countrycode format.
const PHONE_RE = /^\+[1-9]\d{6,14}$/;

export async function GET() {
  const supabase = createServiceSupabase();
  const { data, error } = await supabase
    .from("leads")
    .select("*")
    .order("created_at", { ascending: false });

  if (error) {
    return NextResponse.json({ error: error.message }, { status: 500 });
  }
  return NextResponse.json({ leads: data });
}

export async function POST(req: Request) {
  let body: { name?: string; phone?: string };
  try {
    body = await req.json();
  } catch {
    return NextResponse.json({ error: "Invalid JSON body" }, { status: 400 });
  }

  const phone = (body.phone ?? "").trim();
  const name = (body.name ?? "").trim() || null;

  if (!PHONE_RE.test(phone)) {
    return NextResponse.json(
      { error: "Phone must be in E.164 format, e.g. +14155550123" },
      { status: 400 }
    );
  }

  const supabase = createServiceSupabase();
  const { data, error } = await supabase
    .from("leads")
    .insert({ phone, name, call_status: "pending" })
    .select("*")
    .single();

  if (error) {
    return NextResponse.json({ error: error.message }, { status: 500 });
  }
  return NextResponse.json({ lead: data }, { status: 201 });
}
