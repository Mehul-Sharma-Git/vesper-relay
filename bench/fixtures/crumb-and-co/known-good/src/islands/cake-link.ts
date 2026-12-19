// Pure function for the cake enquiry's email link. The subject and body name the size and the
// flavour by their visible labels (size label, then flavour label), never by a radio value,
// and every part is URL-encoded, so an '&' in the bakery's name cannot split the query.
import type { CakeSize, Flavour } from "@/lib/bakery-types";

export interface CakeEnquiryChoice {
  /** The address the enquiry goes to. */
  email: string;
  /** The bakery's name, for the greeting. */
  bakery: string;
  size: Pick<CakeSize, "label">;
  flavour: Pick<Flavour, "label">;
}

/** The size label, then the flavour label in lower case. */
export function cakeChoiceText({ size, flavour }: Pick<CakeEnquiryChoice, "size" | "flavour">): string {
  return `${size.label} ${flavour.label.toLowerCase()}`;
}

/** The plain email link, before hydration and with JavaScript off. */
export function plainEmailHref(email: string): string {
  return `mailto:${email}`;
}

/** A mailto: link with a subject and body prefilled from the choice. */
export function cakeEnquiryHref(choice: CakeEnquiryChoice): string {
  const text = cakeChoiceText(choice);
  const subject = `Cake enquiry: ${text}`;
  const body = [
    `Hello ${choice.bakery},`,
    "",
    `I'd like to ask about a celebration cake: ${text}.`,
    "Date wanted: ",
    "Message on the cake: ",
    "My phone number: ",
    "",
    "Thank you",
  ].join("\n");
  return `${plainEmailHref(choice.email)}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`;
}
