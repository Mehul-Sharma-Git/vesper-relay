// Adapted from shadcn/ui's Label (https://ui.shadcn.com, MIT licence, (c) 2023 shadcn).
// Imports the scoped @radix-ui/react-label, not the unified `radix-ui` package (components.json).
import * as LabelPrimitive from "@radix-ui/react-label";
import type { ComponentProps } from "react";

import { cn } from "@/lib/utils";

export function Label({ className, ...props }: ComponentProps<typeof LabelPrimitive.Root>) {
  return (
    <LabelPrimitive.Root
      data-slot="label"
      className={cn("mb-2xs block text-label text-foreground", className)}
      {...props}
    />
  );
}
