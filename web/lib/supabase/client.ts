"use client";

import { createClient } from "@supabase/supabase-js";

// Browser client — anon key, read-only by RLS. Used for the initial render
// fallback and for the realtime subscription that keeps the table live.
export function createBrowserSupabase() {
  const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
  const anon = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;
  if (!url || !anon) {
    throw new Error(
      "Missing NEXT_PUBLIC_SUPABASE_URL / NEXT_PUBLIC_SUPABASE_ANON_KEY. See web/.env.example."
    );
  }
  return createClient(url, anon, {
    realtime: { params: { eventsPerSecond: 5 } },
  });
}
