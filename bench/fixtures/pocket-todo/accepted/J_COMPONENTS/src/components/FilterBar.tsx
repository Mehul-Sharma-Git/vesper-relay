import { type Filter, FILTERS } from "@/components/copy";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

export type FilterBarProps = {
  value: Filter;
  onChange: (value: Filter) => void;
  /** The chosen filter's todos are loading: the pressed state has already moved. */
  pending?: boolean;
  className?: string;
};

/**
 * All · Active · Done (components.json, FilterBar): three buttons with aria-pressed, exactly one
 * pressed, in a labelled group. Not a radio group: design.md asks for aria-pressed.
 */
export function FilterBar({ value, onChange, pending = false, className }: FilterBarProps) {
  return (
    <div
      role="group"
      aria-label="Filter"
      aria-busy={pending || undefined}
      className={cn("mt-lg flex gap-lg border-b border-border", className)}
    >
      {FILTERS.map((filter) => (
        <Button
          key={filter.value}
          variant="filter"
          aria-pressed={filter.value === value}
          onClick={() => {
            onChange(filter.value);
          }}
        >
          {filter.label}
        </Button>
      ))}
    </div>
  );
}
