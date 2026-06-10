import { Dashboard } from "@/components/dashboard";
import { createServiceSupabase } from "@/lib/supabase/server";
import type { Lead } from "@/lib/types";

export const dynamic = "force-dynamic";

export default async function Page() {
  let initialLeads: Lead[] = [];
  let configError: string | null = null;

  try {
    const supabase = createServiceSupabase();
    const { data, error } = await supabase
      .from("leads")
      .select("*")
      .order("created_at", { ascending: false });
    if (error) throw error;
    initialLeads = (data as Lead[]) ?? [];
  } catch (e) {
    configError = e instanceof Error ? e.message : "Failed to load leads";
  }

  return <Dashboard initialLeads={initialLeads} configError={configError} />;
}
