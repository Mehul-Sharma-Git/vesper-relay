import type { ComponentProps } from "react";

import { cn } from "@/lib/utils";

/** The name as a link to the main page (SiteHeader, Rail). */
export function Wordmark({ className, ...props }: ComponentProps<"a">) {
  return (
    <a href="/" className={cn("font-display font-bold text-foreground no-underline", className)} {...props}>
      Crumb &amp; Co.
    </a>
  );
}
