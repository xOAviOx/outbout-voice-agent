import type { CallStatus } from "@/lib/types";
import { STATUS_LABEL, cn } from "@/lib/utils";

const STYLES: Record<CallStatus, string> = {
  pending: "bg-surface-2 text-muted ring-border-strong",
  calling: "bg-accent-soft text-accent ring-accent/40",
  completed: "bg-success/10 text-success ring-success/30",
  failed: "bg-hot/10 text-hot ring-hot/30",
  no_answer: "bg-surface-2 text-faint ring-border-strong",
  voicemail: "bg-warm/10 text-warm ring-warm/30",
};

export function StatusBadge({ status }: { status: CallStatus }) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset",
        STYLES[status]
      )}
    >
      {status === "calling" && (
        <span className="relative flex h-1.5 w-1.5">
          <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-accent opacity-75" />
          <span className="relative inline-flex h-1.5 w-1.5 rounded-full bg-accent" />
        </span>
      )}
      {STATUS_LABEL[status]}
    </span>
  );
}
