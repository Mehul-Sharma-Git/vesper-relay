// The cake island: holds the size and flavour choice and builds the email link from their visible
// labels. The server render (and JavaScript off) shows a plain mailto: link with the hint; once
// hydrated the link's subject and body follow the choice. Nothing is posted anywhere.
import { useEffect, useState } from "react";

import { CakeEnquiry } from "@/components/CakeEnquiry";
import type { CakeSize, Contact, Flavour } from "@/lib/bakery-types";

import { cakeEnquiryHref, plainEmailHref } from "./cake-link";

export interface CakeIslandProps {
  sizes: CakeSize[];
  flavours: Flavour[];
  contact: Contact;
  /** The bakery's name, for the email's greeting. */
  bakery: string;
  /** The values checked when the page opens. */
  initialSize: string;
  initialFlavour: string;
  className?: string;
}

export default function CakeIsland({
  sizes,
  flavours,
  contact,
  bakery,
  initialSize,
  initialFlavour,
  className,
}: CakeIslandProps) {
  const [size, setSize] = useState(initialSize);
  const [flavour, setFlavour] = useState(initialFlavour);
  const [hydrated, setHydrated] = useState(false);
  useEffect(() => setHydrated(true), []);

  const sizeChoice = sizes.find((item) => item.value === size);
  const flavourChoice = flavours.find((item) => item.value === flavour);
  const href =
    hydrated && sizeChoice && flavourChoice
      ? cakeEnquiryHref({ email: contact.email, bakery, size: sizeChoice, flavour: flavourChoice })
      : plainEmailHref(contact.email);

  return (
    <CakeEnquiry
      sizes={sizes}
      flavours={flavours}
      size={size}
      flavour={flavour}
      onSizeChange={setSize}
      onFlavourChange={setFlavour}
      href={href}
      hydrated={hydrated}
      contact={contact}
      {...(className ? { className } : {})}
    />
  );
}
