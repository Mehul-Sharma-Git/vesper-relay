// The status island: the open-now line from the visitor's clock, in the bakery's time zone,
// re-evaluated every 60 s. `variant` picks the phone's sticky StatusStrip or the rail's StatusLine.
// Before hydration (and with JavaScript off) both show their neutral "Opening hours" state.
import { StatusLine } from "@/components/StatusLine";
import { StatusStrip } from "@/components/StatusStrip";
import type { Contact, WeekDay } from "@/lib/bakery-types";

import { openingStatus } from "./opening";
import { useNow } from "./use-now";

export interface StatusIslandProps {
  variant: "strip" | "line";
  days: WeekDay[];
  contact: Contact;
  className?: string;
}

export default function StatusIsland({ variant, days, contact, className }: StatusIslandProps) {
  const now = useNow();
  const status = now ? openingStatus(days, now) : null;
  const Component = variant === "strip" ? StatusStrip : StatusLine;
  return <Component status={status} contact={contact} {...(className ? { className } : {})} />;
}
