import "server-only";

import { createClient } from "@supabase/supabase-js";

// Server client — service role key. Bypasses RLS, so it is ONLY ever imported
// from server code (API routes, server components). Never ship this to the
// browser. `server-only` makes a client import a build-time error.
export function createServiceSupabase() {
  const url = process.env.SUPABASE_URL ?? process.env.NEXT_PUBLIC_SUPABASE_URL;
  const key = process.env.SUPABASE_SERVICE_KEY;
  if (!url || !key) {
    throw new Error(
      "Missing SUPABASE_URL / SUPABASE_SERVICE_KEY. See web/.env.example."
    );
  }
  return createClient(url, key, {
    auth: { persistSession: false, autoRefreshToken: false },
  });
}
