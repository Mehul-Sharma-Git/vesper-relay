// Pure functions for the open-now status and today's row. They read the week from props (from
// src/content/bakery.ts) and the instant from the caller, and compute the bakery's own wall clock
// in Europe/London with Intl, whatever time zone the visitor's device is in (summer time included).
import type { OpeningStatus, WeekDay } from "@/lib/bakery-types";

export const BAKERY_TIME_ZONE = "Europe/London";

/** How often the islands re-evaluate the status, in milliseconds. */
export const REFRESH_MS = 60 * 1000;

const WEEKDAY_INDEX: Record<string, number> = { Mon: 0, Tue: 1, Wed: 2, Thu: 3, Fri: 4, Sat: 5, Sun: 6 };

const londonClock = new Intl.DateTimeFormat("en-US", {
  timeZone: BAKERY_TIME_ZONE,
  weekday: "short",
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
});

/** The bakery's wall clock at `at`: the day (Monday 0 … Sunday 6) and minutes since midnight. */
export function bakeryClock(at: Date): { day: number; minutes: number } {
  const parts = Object.fromEntries(londonClock.formatToParts(at).map((part) => [part.type, part.value]));
  const day = WEEKDAY_INDEX[parts["weekday"] ?? ""];
  const hour = Number(parts["hour"]) % 24;
  const minute = Number(parts["minute"]);
  if (day === undefined || Number.isNaN(hour) || Number.isNaN(minute)) {
    throw new Error(`Unexpected time parts from Intl: ${JSON.stringify(parts)}`);
  }
  return { day, minutes: hour * 60 + minute };
}

/** Minutes since midnight from an 'H:MM' string. */
export function toMinutes(time: string): number {
  const [hours, minutes] = time.split(":").map(Number);
  return (hours ?? 0) * 60 + (minutes ?? 0);
}

const isOpenDay = (day: WeekDay | undefined): day is WeekDay & { open: string; close: string } =>
  !!day && !!day.open && !!day.close;

/** The name of today's row in the bakery's time zone, or null when the week is not seven days. */
export function todayName(days: WeekDay[], at: Date): string | null {
  if (days.length !== 7) return null;
  return days[bakeryClock(at).day]?.name ?? null;
}

/**
 * The status line, in the four forms design.md gives:
 * "Open now, until {close}"; "Closed now, opens today at {open}" (before opening);
 * "Closed now, opens {next open day} {open}" (after closing);
 * "Closed today, opens {next open day} {open}" (closed all day).
 * Null when the week is not seven days or has no open day (the components then show "Opening hours").
 */
export function openingStatus(days: WeekDay[], at: Date): OpeningStatus | null {
  if (days.length !== 7) return null;
  const { day, minutes } = bakeryClock(at);
  const today = days[day];
  if (isOpenDay(today)) {
    if (minutes < toMinutes(today.open)) {
      return { open: false, headline: "Closed now", detail: `opens today at ${today.open}` };
    }
    if (minutes < toMinutes(today.close)) {
      return { open: true, headline: "Open now", detail: `until ${today.close}` };
    }
  }
  for (let ahead = 1; ahead <= 7; ahead += 1) {
    const next = days[(day + ahead) % 7];
    if (isOpenDay(next)) {
      return {
        open: false,
        headline: isOpenDay(today) ? "Closed now" : "Closed today",
        detail: `opens ${next.name} ${next.open}`,
      };
    }
  }
  return null;
}
