// Presentation helpers for a WeekDay: how its hours read. No clock logic: today and the open-now
// status come from J_PAGE's islands as props.
import type { WeekDay } from "@/lib/bakery-types";

/** "{open}–{close}", or "Closed" for a day with no hours. */
export function dayHours(day: WeekDay): string {
  return day.open && day.close ? `${day.open}–${day.close}` : "Closed";
}

/** The week as summary lines, consecutive days with the same hours joined ("Tue–Fri {open}–{close}"),
 * open days first, then the closed days ("Mon closed"). */
export function weekSummary(days: WeekDay[]): string[] {
  const groups: WeekDay[][] = [];
  for (const day of days) {
    const last = groups[groups.length - 1];
    const first = last?.[0];
    if (last && first && first.open === day.open && first.close === day.close) last.push(day);
    else groups.push([day]);
  }
  const label = (group: WeekDay[]) => {
    const first = group[0]!;
    const last = group[group.length - 1]!;
    return group.length > 1 ? `${first.short}–${last.short}` : first.short;
  };
  const open = groups.filter((group) => group[0]!.open && group[0]!.close);
  const closed = groups.filter((group) => !(group[0]!.open && group[0]!.close));
  return [
    ...open.map((group) => `${label(group)} ${dayHours(group[0]!)}`),
    ...closed.map((group) => `${label(group)} closed`),
  ];
}

/** The bank-holiday line under the hours, wherever the week is shown. */
export const BANK_HOLIDAY_NOTE = "Bank holiday hours vary: ring us to check.";
