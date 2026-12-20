// Adapted from shadcn/ui's Checkbox (https://ui.shadcn.com, MIT licence, (c) 2023 shadcn).
// Re-themed as Notebook's round tick (components.json, Checkbox): a touch-target hit area
// (spacing.target) holding a smaller circle drawn by ::before, aligned to the text column; the
// focus ring goes on the circle.
// Imports the scoped @radix-ui/react-checkbox (no <style> element), not the unified `radix-ui`.
import * as CheckboxPrimitive from "@radix-ui/react-checkbox";
import { Check } from "lucide-react";
import type { ComponentProps } from "react";

import { cn } from "@/lib/utils";

export type CheckboxProps = Omit<ComponentProps<typeof CheckboxPrimitive.Root>, "disabled"> & {
  /** While its PATCH is in flight: aria-disabled, the tick already shown, further clicks ignored. */
  busy?: boolean;
};

export function Checkbox({ className, busy = false, onCheckedChange, onClick, ...props }: CheckboxProps) {
  return (
    <CheckboxPrimitive.Root
      data-slot="checkbox"
      aria-disabled={busy || undefined}
      data-busy={busy || undefined}
      className={cn(
        "peer relative -ml-[0.6875rem] grid size-target shrink-0 cursor-pointer place-items-center bg-transparent",
        "before:col-start-1 before:row-start-1 before:size-[1.375rem] before:rounded-full before:border-[0.09375rem]",
        "before:border-input before:bg-field before:content-['']",
        "before:transition-[background-color,border-color] before:duration-fast before:ease-move",
        "data-[state=checked]:before:border-primary data-[state=checked]:before:bg-primary",
        "hover:before:border-foreground data-[state=checked]:hover:before:border-primary",
        "focus-visible:outline-none focus-visible:before:outline-3 focus-visible:before:outline-offset-2",
        "focus-visible:before:outline-ring aria-disabled:cursor-default",
        className,
      )}
      onClick={(event) => {
        if (busy) {
          event.preventDefault();
          return;
        }
        onClick?.(event);
      }}
      onCheckedChange={busy ? undefined : onCheckedChange}
      {...props}
    >
      <CheckboxPrimitive.Indicator
        data-slot="checkbox-indicator"
        className="relative col-start-1 row-start-1 grid place-items-center text-primary-foreground"
      >
        <Check aria-hidden="true" className="size-3.5" strokeWidth={3} />
      </CheckboxPrimitive.Indicator>
    </CheckboxPrimitive.Root>
  );
}
