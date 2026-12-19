// The today island: marks today's row (bakery time zone, re-evaluated every 60 s) in the rail's
// HoursTable or the phone's WeekStrip. Before hydration (and with JavaScript off) no row is marked;
// the whole week is in the HTML either way.
import { HoursTable } from "@/components/HoursTable";
import { WeekStrip } from "@/components/WeekStrip";
import type { WeekDay } from "@/lib/bakery-types";

import { todayName } from "./opening";
import { useNow } from "./use-now";

export interface TodayIslandProps {
  variant: "table" | "week";
  days: WeekDay[];
  className?: string;
}

export default function TodayIsland({ variant, days, className }: TodayIslandProps) {
  const now = useNow();
  const today = now ? todayName(days, now) : null;
  const Component = variant === "table" ? HoursTable : WeekStrip;
  return <Component days={days} today={today} {...(className ? { className } : {})} />;
}
