// components.json NotFoundVisit: the 404 page's opening-hours panel, the page's only card. No
// Today mark and no island.
import { Fragment, useId } from "react";

import type { Contact, WeekDay } from "@/lib/bakery-types";
import { cn } from "@/lib/utils";

import { BANK_HOLIDAY_NOTE, dayHours } from "./day-hours";

export interface NotFoundVisitProps {
  days: WeekDay[];
  contact: Contact;
  /** The walk from the station in one line. */
  walk: string;
  className?: string;
}

const cell = "m-0 border-t border-border py-2xs";

export function NotFoundVisit({ days, contact, walk, className }: NotFoundVisitProps) {
  const heading = useId();
  return (
    <section
      aria-labelledby={heading}
      data-region="not-found-visit"
      className={cn("rounded-lg border-2 border-rule bg-surface p-lg", className)}
    >
      <h2 id={heading} className="text-title-lg">
        Opening hours
      </h2>
      <dl className="mt-sm mb-0 grid grid-cols-[auto_1fr]">
        {days.map((day) => (
          <Fragment key={day.name}>
            <dt className={cell}>{day.name}</dt>
            <dd className={cn(cell, "pl-lg text-right font-display tabular-nums")}>{dayHours(day)}</dd>
          </Fragment>
        ))}
      </dl>
      <p className="mt-xs text-small text-muted-foreground">{BANK_HOLIDAY_NOTE}</p>
      <p className="mt-md font-bold">{contact.address}</p>
      <p>{walk}</p>
    </section>
  );
}
