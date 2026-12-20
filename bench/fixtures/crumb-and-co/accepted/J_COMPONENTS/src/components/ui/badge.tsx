// Adapted from shadcn/ui's Badge (https://ui.shadcn.com, MIT licence, (c) 2023 shadcn).
// Re-themed from tokens.json; Slot comes from @radix-ui/react-slot, the seed's import style
// (components.json, radix_ui_note). One variant: notice.
import { Slot } from "@radix-ui/react-slot";
import { cva, type VariantProps } from "class-variance-authority";
import type { ComponentProps } from "react";

import { cn } from "@/lib/utils";

export const badgeVariants = cva("inline-flex w-fit items-center gap-xs", {
  variants: {
    variant: {
      notice: "rounded-full bg-highlight px-md py-xs font-display font-bold text-highlight-foreground",
    },
    size: {
      default: "text-body",
    },
  },
  defaultVariants: { variant: "notice", size: "default" },
});

export type BadgeProps = ComponentProps<"span"> &
  VariantProps<typeof badgeVariants> & {
    asChild?: boolean;
  };

export function Badge({ className, variant, size, asChild = false, ...props }: BadgeProps) {
  const Component = asChild ? Slot : "span";
  return (
    <Component data-slot="badge" className={cn(badgeVariants({ variant, size }), className)} {...props} />
  );
}
