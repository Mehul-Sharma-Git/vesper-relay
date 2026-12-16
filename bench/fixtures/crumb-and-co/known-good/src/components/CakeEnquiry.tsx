// components.json CakeEnquiry: the cake island's markup. A form that never submits: the notice,
// the size and flavour radios, the email and call actions, and the preview line. J_PAGE owns the
// state and builds `href` (the mailto: link); with `hydrated` false (server render, JavaScript
// off) the preview is the plain hint, with no live region.
import { Button } from "@/components/ui/button";
import type { CakeSize, Contact, Flavour } from "@/lib/bakery-types";
import { cn } from "@/lib/utils";

import { FlavourChip } from "./FlavourChip";
import { NoticePill } from "./NoticePill";
import { SizeChoice } from "./SizeChoice";

export interface CakeEnquiryProps {
  sizes: CakeSize[];
  flavours: Flavour[];
  /** The checked size's value. */
  size: string;
  /** The checked flavour's value. */
  flavour: string;
  onSizeChange: (value: string) => void;
  onFlavourChange: (value: string) => void;
  /** The email link: plain before hydration, prefilled from the choice after. */
  href: string;
  hydrated: boolean;
  contact: Contact;
  className?: string;
}

const preview = "mt-sm text-small text-muted-foreground";

export function CakeEnquiry({
  sizes,
  flavours,
  size,
  flavour,
  onSizeChange,
  onFlavourChange,
  href,
  hydrated,
  contact,
  className,
}: CakeEnquiryProps) {
  const sizeLabel = sizes.find((item) => item.value === size)?.label ?? "";
  const flavourLabel = flavours.find((item) => item.value === flavour)?.label ?? "";
  return (
    <form
      aria-label="Cake enquiry"
      data-region="cake-enquiry"
      className={className}
      onSubmit={(event) => event.preventDefault()}
    >
      <NoticePill className="mb-lg">At least 10 days' notice</NoticePill>
      <fieldset data-region="cake-sizes" className="m-0 mb-lg min-w-0 border-0 p-0">
        <legend className="mb-sm p-0 font-display text-label">Size</legend>
        <div className="grid grid-cols-3 items-end gap-xs">
          {sizes.map((item) => (
            <SizeChoice key={item.value} {...item} checked={item.value === size} onChange={onSizeChange} />
          ))}
        </div>
      </fieldset>
      <fieldset data-region="cake-flavours" className="m-0 mb-lg min-w-0 border-0 p-0">
        <legend className="mb-sm p-0 font-display text-label">Flavour</legend>
        <div className="flex flex-wrap gap-xs">
          {flavours.map((item) => (
            <FlavourChip
              key={item.value}
              {...item}
              checked={item.value === flavour}
              onChange={onFlavourChange}
            />
          ))}
        </div>
      </fieldset>
      <div data-region="cake-actions" className="mt-md flex flex-wrap gap-xs">
        <Button asChild variant="primary">
          <a href={href}>Email us about a cake</a>
        </Button>
        <Button asChild variant="outline">
          <a href={contact.phoneHref}>Call {contact.phone}</a>
        </Button>
      </div>
      {hydrated ? (
        <p aria-live="polite" data-region="cake-preview" className={cn(preview)}>
          Your email will start: {sizeLabel} {flavourLabel.toLowerCase()} cake.
        </p>
      ) : (
        <p data-region="cake-preview" className={preview}>
          Put the size, flavour, date and message in your email.
        </p>
      )}
    </form>
  );
}
