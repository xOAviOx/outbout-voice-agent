"use client";

import { useState } from "react";

interface Props {
  pendingCount: number;
  callingCount: number;
  running: boolean;
  maxConcurrent: number;
  onMaxConcurrentChange: (n: number) => void;
  onRun: () => void;
  onStop: () => void;
}

export function CampaignBar({
  pendingCount,
  callingCount,
  running,
  maxConcurrent,
  onMaxConcurrentChange,
  onRun,
  onStop,
}: Props) {
  const [hint, setHint] = useState(false);

  return (
    <div className="flex flex-wrap items-center gap-3 rounded-xl border border-border bg-surface/60 px-4 py-3 backdrop-blur">
      <div className="flex items-center gap-2 text-sm">
        <span className="font-medium text-ink">Campaign</span>
        <span className="text-faint">·</span>
        <span className="text-muted">
          {pendingCount} pending · {callingCount} on call
        </span>
      </div>

      <div className="ml-auto flex items-center gap-3">
        <label
          className="flex items-center gap-2 text-xs text-muted"
          onMouseEnter={() => setHint(true)}
          onMouseLeave={() => setHint(false)}
        >
          Max concurrent
          <input
            type="number"
            min={1}
            max={10}
            value={maxConcurrent}
            onChange={(e) => onMaxConcurrentChange(Math.max(1, Math.min(10, Number(e.target.value) || 1)))}
            className="w-14 rounded-md border border-border bg-surface-2 px-2 py-1 text-center text-sm text-ink outline-none focus:border-accent"
          />
        </label>

        {running ? (
          <button
            onClick={onStop}
            className="rounded-lg bg-hot/15 px-3.5 py-2 text-sm font-medium text-hot ring-1 ring-inset ring-hot/30 transition hover:bg-hot/25"
          >
            Stop
          </button>
        ) : (
          <button
            onClick={onRun}
            disabled={pendingCount === 0}
            className="rounded-lg bg-surface-2 px-3.5 py-2 text-sm font-medium text-ink ring-1 ring-inset ring-border-strong transition hover:bg-accent hover:text-white disabled:opacity-40"
          >
            Run campaign
          </button>
        )}
      </div>
      {hint && (
        <p className="w-full text-[11px] text-faint">
          The campaign dials pending leads, keeping at most this many calls live at once.
        </p>
      )}
    </div>
  );
}
