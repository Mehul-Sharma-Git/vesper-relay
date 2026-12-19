// components.json BakeGroup: a heading with its descriptor, a rule, then the bakes.
import type { BakeCategory } from "@/lib/bakery-types";
import { cn } from "@/lib/utils";

export interface BakeGroupProps {
  category: BakeCategory;
  className?: string;
}

export function BakeGroup({ category, className }: BakeGroupProps) {
  return (
    <div data-region={`bakes-${category.id}`} className={cn("min-w-0", className)}>
      <h3 className="flex flex-wrap items-baseline gap-x-xs border-b-2 border-rule pb-xs text-title">
        {category.title}{" "}
        <small className="font-body text-small leading-[inherit] font-normal text-muted-foreground">
          {category.descriptor}
        </small>
      </h3>
      <ul className="m-0 list-none p-0">
        {category.items.map((item) => (
          <li key={item.name} className="border-b border-border py-sm">
            <b className="block [overflow-wrap:anywhere]">{item.name}</b>
            <span className="text-small text-muted-foreground">{item.descriptor}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
