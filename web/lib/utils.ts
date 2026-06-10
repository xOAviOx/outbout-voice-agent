import type { CallStatus, Score } from "./types";

export function cn(...parts: Array<string | false | null | undefined>): string {
  return parts.filter(Boolean).join(" ");
}

export function timeAgo(iso: string): string {
  const then = new Date(iso).getTime();
  const secs = Math.max(1, Math.floor((Date.now() - then) / 1000));
  if (secs < 60) return `${secs}s ago`;
  const mins = Math.floor(secs / 60);
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  const days = Math.floor(hrs / 24);
  return `${days}d ago`;
}

export const STATUS_LABEL: Record<CallStatus, string> = {
  pending: "Pending",
  calling: "Calling",
  completed: "Completed",
  failed: "Failed",
  no_answer: "No answer",
  voicemail: "Voicemail",
};

export const SCORE_LABEL: Record<Score, string> = {
  hot: "Hot",
  warm: "Warm",
  cold: "Cold",
};

/** A lead can be (re)dialed unless a call is currently in flight. */
export function isDialable(status: CallStatus): boolean {
  return status !== "calling";
}
