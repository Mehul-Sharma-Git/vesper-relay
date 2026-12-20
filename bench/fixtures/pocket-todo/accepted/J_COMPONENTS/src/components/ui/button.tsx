// Adapted from shadcn/ui's Button (https://ui.shadcn.com, MIT licence, (c) 2023 shadcn).
// Re-themed: every colour, radius and duration comes from the generated theme (tokens.json).
import { Slot } from "@radix-ui/react-slot";
import type { ComponentProps, MouseEvent } from "react";

import { cn } from "@/lib/utils";

import { buttonVariants, type ButtonVariant, defaultSize } from "./button-variants";

export type ButtonProps = Omit<ComponentProps<"button">, "disabled"> & {
  variant?: ButtonVariant;
  /** `default` (filled padding) or `text` (a text button's padding); each variant has its own default. */
  size?: "default" | "text";
  /**
   * While the request this button started is in flight: `aria-disabled`, clicks (and the implicit
   * submit of Enter in a field) do nothing, focus stays and the label does not change.
   */
  busy?: boolean;
  /** Render the child element (a link, say) with the button's styles instead of a <button>. */
  asChild?: boolean;
};

export function Button({
  className,
  variant = "primary",
  size,
  busy = false,
  asChild = false,
  type = "button",
  onClick,
  ...props
}: ButtonProps) {
  const Component = asChild ? Slot : "button";
  const handleClick = (event: MouseEvent<HTMLButtonElement>) => {
    if (busy) {
      event.preventDefault();
      return;
    }
    onClick?.(event);
  };
  return (
    <Component
      data-slot="button"
      type={asChild ? undefined : type}
      aria-disabled={busy || undefined}
      data-busy={busy || undefined}
      className={cn(buttonVariants({ variant, size: size ?? defaultSize(variant) }), className)}
      onClick={handleClick}
      {...props}
    />
  );
}
