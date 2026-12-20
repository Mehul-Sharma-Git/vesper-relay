import { ChevronDown } from "lucide-react";
import type { ComponentProps } from "react";

import { cn } from "@/lib/utils";

export type ListToggleProps = Omit<ComponentProps<"button">, "children" | "id" | "type"> & {
  /** The current list's name: the visible text; the accessible name is "List: <name>". */
  name: string;
  /** Whether #list-panel is open (phone). */
  expanded: boolean;
  onToggle: () => void;
};

/**
 * The phone headline that opens the list sheet (components.json, ListToggle): id=list-toggle,
 * aria-controls=list-panel, the same <nav> that is the laptop sidebar. Hidden from 720px.
 */
export function ListToggle({ name, expanded, onToggle, className, ...props }: ListToggleProps) {
  return (
    <button
      type="button"
      id="list-toggle"
      aria-expanded={expanded}
      aria-controls="list-panel"
      onClick={onToggle}
      className={cn(
        "group mt-2xs inline-flex min-h-target max-w-full cursor-pointer items-center gap-xs border-b-2 border-input pb-2xs",
        "text-left font-display text-display-phone text-foreground aria-expanded:border-primary wide:hidden",
        className,
      )}
      {...props}
    >
      <span className="sr-only">List:</span> <span className="min-w-0 [overflow-wrap:anywhere]">{name}</span>
      <ChevronDown
        aria-hidden="true"
        strokeWidth={1.75}
        className="size-7 shrink-0 text-primary transition-transform duration-fast ease-move group-aria-expanded:rotate-180 motion-reduce:transition-none"
      />
    </button>
  );
}
