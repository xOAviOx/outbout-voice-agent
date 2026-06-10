export type CallStatus =
  | "pending"
  | "calling"
  | "completed"
  | "failed"
  | "no_answer"
  | "voicemail";

export type Score = "hot" | "warm" | "cold";

export interface Lead {
  id: string;
  phone: string;
  name: string | null;
  room_name: string | null;
  call_status: CallStatus;
  qualified: boolean;
  score: Score | null;
  intent: string | null;
  property_type: string | null;
  budget: string | null;
  location: string | null;
  timeline: string | null;
  financing: string | null;
  callback_time: string | null;
  consent: boolean;
  summary: string | null;
  transcript: string | null;
  created_at: string;
  updated_at: string;
}

export interface NewLead {
  name?: string;
  phone: string;
}
