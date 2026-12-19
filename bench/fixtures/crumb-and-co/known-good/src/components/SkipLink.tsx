// components.json SkipLink: the first focusable element; off-screen until focused.
import { cn } from "@/lib/utils";

export function SkipLink({ className }: { className?: string }) {
  return (
    <a
      href="#main"
      data-region="skip-link"
      className={cn(
        "absolute top-[calc(var(--spacing-3xl)*-2)] left-md z-30 rounded-sm border-2 border-rule bg-surface px-md py-sm text-foreground focus:top-xs",
        className,
      )}
    >
      Skip to main content
    </a>
  );
}
