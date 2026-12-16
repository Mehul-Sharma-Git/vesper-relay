// components.json Rail: from 900 px, the column with the wordmark, the status line, the week,
// the bank-holiday note and the contact details. It follows StatusLine's and HoursTable's states.
// J_PAGE may pass its status and today islands in the statusLine and hoursTable slots, so the rest
// of the rail stays static HTML.
import type { ReactNode } from "react";

import { Button } from "@/components/ui/button";
import type { Contact, OpeningStatus, WeekDay } from "@/lib/bakery-types";
import { cn } from "@/lib/utils";

import { BANK_HOLIDAY_NOTE } from "./day-hours";
import { HoursTable } from "./HoursTable";
import { StatusLine } from "./StatusLine";
import { Wordmark } from "./Wordmark";

export interface RailProps {
  days: WeekDay[];
  today: string | null;
  status: OpeningStatus | null;
  contact: Contact;
  /** Replaces the StatusLine built from `status` (an island, say). */
  statusLine?: ReactNode;
  /** Replaces the HoursTable built from `days` and `today`. */
  hoursTable?: ReactNode;
  className?: string;
}

export function Rail({ days, today, status, contact, statusLine, hoursTable, className }: RailProps) {
  return (
    <div className={cn("border-r-2 border-rule bg-surface", className)}>
      <aside
        aria-label="Opening hours and contact"
        data-region="rail"
        className="sticky top-0 max-h-screen overflow-auto p-xl"
      >
        <Wordmark
          data-region="rail-wordmark"
          className="-mt-2xs mb-md flex min-h-control items-center text-wordmark"
        />
        {statusLine ?? <StatusLine status={status} contact={contact} />}
        {hoursTable ?? <HoursTable days={days} today={today} />}
        <p className="mt-xs text-small text-muted-foreground">{BANK_HOLIDAY_NOTE}</p>
        <div data-region="rail-contact" className="mt-md border-t-2 border-rule pt-md">
          <p>
            <b>{contact.address}</b>
          </p>
          <p>
            <a href={`mailto:${contact.email}`}>{contact.email}</a>
          </p>
          <div className="mt-md flex flex-wrap gap-xs">
            <Button asChild variant="primary">
              <a href={contact.phoneHref}>Call {contact.phone}</a>
            </Button>
          </div>
        </div>
      </aside>
    </div>
  );
}
