import "server-only";

import { AgentDispatchClient } from "livekit-server-sdk";

/*
  Outbound call dispatch.

  We create an *explicit agent dispatch* into a fresh room and pass the lead
  context as JSON metadata. The Python worker picks up the dispatch, reads the
  metadata, and places the actual SIP call out over the Twilio trunk itself
  (see agent/agent.py). This keeps the telephony seam entirely in the worker —
  swapping Twilio for Telnyx later is a worker-side trunk change, not a web one.
*/

function env(name: string): string {
  const v = process.env[name];
  if (!v) throw new Error(`Missing env ${name}. See web/.env.example.`);
  return v;
}

export interface DispatchInput {
  leadId: string;
  phone: string;
  name: string | null;
  roomName: string;
}

export async function dispatchOutboundCall(input: DispatchInput): Promise<string> {
  const livekitUrl = env("LIVEKIT_URL");
  const apiKey = env("LIVEKIT_API_KEY");
  const apiSecret = env("LIVEKIT_API_SECRET");
  const agentName = process.env.AGENT_NAME ?? "outbound-caller";

  const client = new AgentDispatchClient(livekitUrl, apiKey, apiSecret);

  const metadata = JSON.stringify({
    lead_id: input.leadId,
    phone: input.phone,
    name: input.name,
  });

  const dispatch = await client.createDispatch(input.roomName, agentName, {
    metadata,
  });

  return dispatch.id;
}

export function roomNameForLead(leadId: string): string {
  // Short, unique, traceable back to the lead.
  return `call-${leadId.slice(0, 8)}-${Date.now().toString(36)}`;
}
