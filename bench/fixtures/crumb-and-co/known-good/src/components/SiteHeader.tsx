// components.json SiteHeader: wordmark and SectionNav. From 900 px the page's wordmark moves to the
// rail; the 404 page keeps it at every width and has no nav.
import { cn } from "@/lib/utils";

import { SectionNav } from "./SectionNav";
import { Wordmark } from "./Wordmark";

export interface SiteHeaderProps {
  variant?: "page" | "not-found";
  className?: string;
}

export function SiteHeader({ variant = "page", className }: SiteHeaderProps) {
  const page = variant === "page";
  return (
    <header
      data-region="header"
      className={cn(
        "flex min-h-[calc(var(--spacing-control-lg)+var(--spacing-sm))] flex-wrap items-center gap-x-xs",
        page ? "min-[56.25rem]:justify-end" : "min-[56.25rem]:justify-between",
        className,
      )}
    >
      <Wordmark
        data-region="wordmark"
        className={cn(
          "mr-auto py-xs text-title leading-[inherit]",
          page ? "min-[56.25rem]:hidden" : "min-[56.25rem]:text-wordmark",
        )}
      />
      {page && <SectionNav />}
    </header>
  );
}
