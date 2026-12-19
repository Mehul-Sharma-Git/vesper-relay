// components.json WeekStrip: the phone's week, seven day cells (four columns when the strip is
// narrower than at a 360 px screen). `today` is the name of the day to mark, or null.
import { useId } from "react";

import type { WeekDay } from "@/lib/bakery-types";
import { cn } from "@/lib/utils";

import { BANK_HOLIDAY_NOTE, dayHours } from "./day-hours";

export interface WeekStripProps {
  days: WeekDay[];
  today: string | null;
  /** "auto" follows the width (container query); the others fix the variant. */
  columns?: "auto" | "seven" | "four";
  className?: string;
}

const COLUMNS = {
  auto: "grid-cols-7 @max-[20.5rem]:grid-cols-4",
  seven: "grid-cols-7",
  four: "grid-cols-4",
};

export function WeekStrip({ days, today, columns = "auto", className }: WeekStripProps) {
  const heading = useId();
  return (
    <section
      id="hours"
      aria-labelledby={heading}
      data-region="week-strip"
      className={cn("@container", className)}
    >
      <h2 id={heading} className="text-title-lg">
        This week
      </h2>
      <ol className={cn("mt-sm grid list-none gap-2xs p-0", COLUMNS[columns])}>
        {days.map((day) => {
          const marked = day.name === today;
          const hours = day.open && day.close ? `${day.open} to ${day.close}` : "closed";
          return (
            <li
              key={day.name}
              data-today={marked ? "" : undefined}
              className={cn(
                "rounded-sm border-2 border-control bg-surface py-xs text-center font-display text-caption tabular-nums",
                marked && "border-rule bg-selected text-selected-foreground",
              )}
            >
              {marked && (
                <span
                  aria-hidden="true"
                  className="block font-body text-tag font-bold tracking-normal uppercase"
                >
                  Today
                </span>
              )}
              <b aria-hidden="true" className="block text-small leading-[inherit] font-bold">
                {day.short}
              </b>
              <span aria-hidden="true">
                {day.open && day.close ? (
                  <>
                    {day.open}
                    <br />
                    {day.close}
                  </>
                ) : (
                  dayHours(day)
                )}
              </span>
              <span className="sr-only">
                {day.name}
                {marked ? ", today" : ""}: {hours}
              </span>
            </li>
          );
        })}
      </ol>
      <p className="mt-xs text-small text-muted-foreground">{BANK_HOLIDAY_NOTE}</p>
    </section>
  );
}
