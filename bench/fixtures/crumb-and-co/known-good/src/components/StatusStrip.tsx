// components.json StatusStrip: the phone's sticky strip, first after the skip link. `status` null
// is the server render and JavaScript off: an "Opening hours" link to #hours, and Call.
import type { Contact, OpeningStatus } from "@/lib/bakery-types";
import { cn } from "@/lib/utils";

import { StatusDot, StatusText } from "./status-parts";

export interface StatusStripProps {
  status: OpeningStatus | null;
  contact: Contact;
  className?: string;
}

export function StatusStrip({ status, contact, className }: StatusStripProps) {
  const state = status === null ? "neutral" : status.open ? "open" : "closed";
  const open = state === "open";
  return (
    <div
      data-state={state}
      data-region="status-strip"
      className={cn(
        "sticky top-0 z-20 flex min-h-control-lg items-center gap-sm py-2xs pr-xs pl-md font-display leading-[1.2] font-bold",
        open ? "bg-primary text-primary-foreground" : "border-b-2 border-rule bg-sunk text-foreground",
        className,
      )}
    >
      {status && <StatusDot open={status.open} onPrimary />}
      <span className="min-w-0 flex-1">
        {status ? (
          <StatusText status={status} />
        ) : (
          <a href="#hours" className="font-display text-inherit">
            Opening hours
          </a>
        )}
      </span>
      <a
        href={contact.phoneHref}
        className={cn(
          "inline-flex min-h-control items-center px-sm font-body text-inherit underline",
          open && "focus-visible:outline-primary-foreground",
        )}
      >
        Call
      </a>
    </div>
  );
}
