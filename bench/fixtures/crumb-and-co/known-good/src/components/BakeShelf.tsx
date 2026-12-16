// components.json BakeShelf: today's bakes, the sell-out line and a BakeGroup per category.
import { useId } from "react";

import type { BakeCategory } from "@/lib/bakery-types";
import { cn } from "@/lib/utils";

import { BakeGroup } from "./BakeGroup";

export interface BakeShelfProps {
  categories: BakeCategory[];
  /** "responsive" switches at 900 px; the others fix the variant. */
  layout?: "responsive" | "stacked" | "three-columns";
  className?: string;
}

const GRID = {
  stacked: "",
  "three-columns": "grid-cols-[5fr_4fr_4fr] gap-xl",
  responsive: "min-[56.25rem]:grid-cols-[5fr_4fr_4fr] min-[56.25rem]:gap-xl",
};

export function BakeShelf({ categories, layout = "responsive", className }: BakeShelfProps) {
  const heading = useId();
  return (
    <section
      id="bakes"
      aria-labelledby={heading}
      data-region="bakes"
      className={cn("pt-2xl pb-xs", className)}
    >
      <div className="mb-md">
        <h2 id={heading} className="text-heading-sm min-[56.25rem]:text-heading-lg">
          Today's bakes
        </h2>
        <p className="mt-xs max-w-measure text-muted-foreground">
          Baked every morning. They sell out, often by early afternoon.
        </p>
      </div>
      <div className={cn("grid gap-lg", GRID[layout])}>
        {categories.map((category) => (
          <BakeGroup key={category.id} category={category} />
        ))}
      </div>
    </section>
  );
}
