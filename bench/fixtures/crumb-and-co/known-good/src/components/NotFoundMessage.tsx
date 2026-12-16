// components.json NotFoundMessage: the 404 page's message and its two actions.
import { Button } from "@/components/ui/button";
import type { Contact } from "@/lib/bakery-types";
import { cn } from "@/lib/utils";

export interface NotFoundMessageProps {
  contact: Contact;
  className?: string;
}

export function NotFoundMessage({ contact, className }: NotFoundMessageProps) {
  return (
    <div data-region="not-found" className={className}>
      <h1
        className={cn(
          "max-w-[14ch] text-display-sm min-[37.5rem]:text-display-md min-[56.25rem]:text-display-lg",
        )}
      >
        We can't find that page.
      </h1>
      <p className="mt-md max-w-measure text-lead text-muted-foreground">
        The link may be old, or the address may have a typo. Our bakes, hours and cakes are all on the main
        page.
      </p>
      <div data-region="not-found-actions" className="mt-md flex flex-wrap gap-xs">
        <Button asChild variant="primary">
          <a href="/">Go to the main page</a>
        </Button>
        <Button asChild variant="outline">
          <a href={contact.phoneHref}>Call {contact.phone}</a>
        </Button>
      </div>
    </div>
  );
}
