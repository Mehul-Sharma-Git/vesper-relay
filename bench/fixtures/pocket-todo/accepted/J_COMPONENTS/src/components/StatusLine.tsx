import { CircleAlert, CircleCheck, RefreshCw } from "lucide-react";
import type { ComponentProps } from "react";

import { cn } from "@/lib/utils";

export type StatusTone = "saved" | "notice" | "error";

export type StatusMessage = {
  tone: StatusTone;
  /** The lead in bold ("Not saved.", "Not deleted."), so the meaning never rests on colour. */
  lead?: string;
  text: string;
};

export type StatusLineProps = Omit<ComponentProps<"footer">, "children"> & {
  /** The message to show until the next action replaces it; none leaves the region empty. */
  message?: StatusMessage | null | undefined;
};

const ICONS = { saved: CircleCheck, notice: RefreshCw, error: CircleAlert } as const;

/**
 * The one persistent status region (components.json, StatusLine): a <footer> after <main> holding
 * <p id=status role=status>. The <p> always exists so the live region announces each new message;
 * empty, it takes no room. Sticky to the bottom of the screen under a long list.
 */
export function StatusLine({ message, className, ...props }: StatusLineProps) {
  const Icon = message ? ICONS[message.tone] : null;
  return (
    <footer
      data-slot="status-line"
      className={cn(
        "sticky bottom-0 z-1 w-full bg-background",
        message
          ? "border-t border-border px-lg pt-sm pb-[calc(var(--spacing-sm)+env(safe-area-inset-bottom))] wide:max-w-measure wide:border-t-0 wide:px-xl wide:pb-lg roomy:px-3xl"
          : "p-0",
        className,
      )}
      {...props}
    >
      <p
        id="status"
        role="status"
        data-tone={message?.tone}
        className={cn(
          "flex items-start gap-xs text-meta text-pretty empty:hidden",
          message?.tone === "saved" && "text-muted-foreground",
          message?.tone === "notice" &&
            "rounded-sm border-l-4 border-notice-border bg-notice p-sm text-foreground",
          message?.tone === "error" &&
            "rounded-sm border-l-4 border-destructive bg-danger-surface p-sm text-foreground",
        )}
      >
        {message && Icon ? (
          <>
            <Icon
              aria-hidden="true"
              className={cn(
                "mt-[0.0625rem] size-[1.125rem] shrink-0",
                message.tone === "saved" && "text-primary",
                message.tone === "notice" && "text-notice-border",
                message.tone === "error" && "text-destructive",
              )}
            />
            <span>
              {message.lead ? <strong className="font-semibold">{message.lead}</strong> : null}
              {message.lead ? " " : null}
              {message.text}
            </span>
          </>
        ) : null}
      </p>
    </footer>
  );
}
