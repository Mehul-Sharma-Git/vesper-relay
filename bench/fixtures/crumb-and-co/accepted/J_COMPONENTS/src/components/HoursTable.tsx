// components.json HoursTable: the week in the rail (shadcn table). `today` is the name of the day
// to mark, or null to mark none (the server render and JavaScript off).
import { Table, TableBody, TableCaption, TableCell, TableHead, TableRow } from "@/components/ui/table";
import type { WeekDay } from "@/lib/bakery-types";
import { cn } from "@/lib/utils";

import { dayHours } from "./day-hours";

export interface HoursTableProps {
  days: WeekDay[];
  today: string | null;
  className?: string;
}

export function HoursTable({ days, today, className }: HoursTableProps) {
  return (
    <Table data-region="rail-hours" className={className}>
      <TableCaption className="sr-only">Opening hours, Monday to Sunday</TableCaption>
      <TableBody>
        {days.map((day) => {
          const marked = day.name === today;
          return (
            <TableRow
              key={day.name}
              data-today={marked ? "" : undefined}
              className={cn(marked && "bg-selected text-selected-foreground [&>*]:font-bold")}
            >
              <TableHead scope="row">
                {day.name}
                {marked && <span className="ml-xs font-body text-tag font-bold uppercase">Today</span>}
              </TableHead>
              <TableCell>{dayHours(day)}</TableCell>
            </TableRow>
          );
        })}
      </TableBody>
    </Table>
  );
}
