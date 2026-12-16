// components.json SiteFooter: the name and tagline, the address, phone and email, and the week as
// summary lines. Stacked below 900 px, three columns from 900 px.
import type { Contact, WeekDay } from "@/lib/bakery-types";
import { cn } from "@/lib/utils";

import { weekSummary } from "./day-hours";

export interface SiteFooterProps {
  days: WeekDay[];
  contact: Contact;
  tagline: string;
  /** "responsive" switches at 900 px; the others fix the variant. */
  layout?: "responsive" | "stacked" | "three-columns";
  className?: string;
}

const GRID = {
  stacked: "",
  "three-columns": "grid-cols-[2fr_1fr_1fr]",
  responsive: "min-[56.25rem]:grid-cols-[2fr_1fr_1fr]",
};

export function SiteFooter({ days, contact, tagline, layout = "responsive", className }: SiteFooterProps) {
  return (
    <footer
      data-region="footer"
      className={cn("mt-3xl grid gap-md border-t-2 border-rule pt-xl pb-2xl", GRID[layout], className)}
    >
      <div>
        <p className="font-display text-title-lg leading-[inherit]">Crumb &amp; Co.</p>
        <p className="text-muted-foreground">{tagline}</p>
      </div>
      <div>
        <p>{contact.address}</p>
        <p>
          <a href={contact.phoneHref}>{contact.phone}</a>
        </p>
        <p>
          <a href={`mailto:${contact.email}`}>{contact.email}</a>
        </p>
      </div>
      <div>
        {weekSummary(days).map((line) => (
          <p key={line}>{line}</p>
        ))}
      </div>
    </footer>
  );
}
