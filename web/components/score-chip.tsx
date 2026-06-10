import type { Score } from "@/lib/types";
import { SCORE_LABEL, cn } from "@/lib/utils";

const STYLES: Record<Score, string> = {
  hot: "bg-hot/15 text-hot ring-hot/30",
  warm: "bg-warm/15 text-warm ring-warm/30",
  cold: "bg-cold/15 text-cold ring-cold/30",
};

const DOT: Record<Score, string> = {
  hot: "bg-hot",
  warm: "bg-warm",
  cold: "bg-cold",
};

export function ScoreChip({ score }: { score: Score | null }) {
  if (!score) return <span className="text-faint text-xs">—</span>;
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-md px-2 py-0.5 text-xs font-semibold uppercase tracking-wide ring-1 ring-inset",
        STYLES[score]
      )}
    >
      <span className={cn("h-1.5 w-1.5 rounded-full", DOT[score])} />
      {SCORE_LABEL[score]}
    </span>
  );
}
