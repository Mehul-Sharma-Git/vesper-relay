// Adapted from shadcn/ui's Empty (https://ui.shadcn.com, MIT licence, (c) 2023 shadcn): Empty,
// EmptyHeader, EmptyTitle and EmptyDescription only (no EmptyMedia). Re-themed for Notebook
// (components.json, EmptyState): left-aligned, no dashed border, no icon tile.
import type { ComponentProps } from "react";

import { cn } from "@/lib/utils";

export function Empty({ className, ...props }: ComponentProps<"div">) {
  return (
    <div data-slot="empty" className={cn("border-b border-border pt-2xl pb-xl", className)} {...props} />
  );
}

export function EmptyHeader({ className, ...props }: ComponentProps<"div">) {
  return <div data-slot="empty-header" className={cn("flex flex-col gap-xs", className)} {...props} />;
}

export function EmptyTitle({ className, ...props }: ComponentProps<"p">) {
  return (
    <p
      data-slot="empty-title"
      className={cn("font-display text-title text-foreground", className)}
      {...props}
    />
  );
}

export function EmptyDescription({ className, ...props }: ComponentProps<"p">) {
  return (
    <p
      data-slot="empty-description"
      className={cn("max-w-[34ch] text-body text-pretty text-muted-foreground", className)}
      {...props}
    />
  );
}
