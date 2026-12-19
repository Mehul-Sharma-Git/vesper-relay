// components.json StatusLine: the rail's line above the hours. `status` null is the server render
// and JavaScript off ("Opening hours", no dot). J_PAGE computes the status and refreshes it every
// 60 s; the line swaps silently (no live region) and keeps one height in every variant.
import type { Contact, OpeningStatus } from "@/lib/bakery-types";
import { cn } from "@/lib/utils";

import { StatusDot, StatusText } from "./status-parts";

export interface StatusLineProps {
  status: OpeningStatus | null;
  /** Shared with StatusStrip's interface; the rail shows the contact details below the hours. */
  contact: Contact;
  className?: string;
}

export function StatusLine({ status, className }: StatusLineProps) {
  const state = status === null ? "neutral" : status.open ? "open" : "closed";
  return (
    <p
      data-state={state}
      data-region="rail-status"
      className={cn(
        "mb-md flex min-h-[calc(var(--text-title-lg)*var(--text-title-lg--line-height))] items-center gap-sm font-display text-title-lg font-bold",
        className,
      )}
    >
      {status && <StatusDot open={status.open} />}
      <span>{status ? <StatusText status={status} /> : "Opening hours"}</span>
    </p>
  );
}
