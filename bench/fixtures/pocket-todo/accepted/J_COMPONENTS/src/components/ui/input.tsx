// Adapted from shadcn/ui's Input (https://ui.shadcn.com, MIT licence, (c) 2023 shadcn).
// Re-themed (components.json, Input): touch-target tall, body-size text so iOS does not zoom, the
// ring outline as the only focus indicator, and a thicker destructive border when aria-invalid.
import type { ComponentProps } from "react";

import { cn } from "@/lib/utils";

export function Input({ className, type = "text", ...props }: ComponentProps<"input">) {
  return (
    <input
      type={type}
      data-slot="input"
      className={cn(
        "min-h-target w-full min-w-0 rounded-md border border-input bg-field px-sm text-body text-foreground",
        "focus-visible:border-ring focus-visible:outline-3 focus-visible:outline-offset-0 focus-visible:outline-ring",
        "aria-invalid:border-2 aria-invalid:border-destructive",
        className,
      )}
      {...props}
    />
  );
}
