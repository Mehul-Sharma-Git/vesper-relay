// components.json FindUs: the street map and the walk panel (address, the walk in one sentence,
// "Get directions" in a new tab). Stacked below 900 px, side by side from 900 px.
import { useId } from "react";

import { Button } from "@/components/ui/button";
import type { Contact } from "@/lib/bakery-types";
import { cn } from "@/lib/utils";

import { StreetMap, type StreetMapProps } from "./StreetMap";

export interface FindUsProps {
  contact: Contact;
  /** The walk from the station in one sentence. */
  walk: string;
  /** An https link to the directions page of an open map service. */
  directionsHref: string;
  map: Omit<StreetMapProps, "size" | "className">;
  /** "responsive" switches at 900 px; the others fix the variant. */
  layout?: "responsive" | "stacked" | "side-by-side";
  className?: string;
}

const SECTION = {
  stacked: "-mx-gutter mt-lg",
  "side-by-side": "mt-xl grid grid-cols-[3fr_2fr] overflow-hidden rounded-lg border-2 border-rule",
  responsive:
    "-mx-gutter mt-lg min-[56.25rem]:mx-0 min-[56.25rem]:mt-xl min-[56.25rem]:grid min-[56.25rem]:grid-cols-[3fr_2fr] min-[56.25rem]:overflow-hidden min-[56.25rem]:rounded-lg min-[56.25rem]:border-2 min-[56.25rem]:border-rule",
};
const WALK = {
  stacked: "border-b-2 border-rule px-gutter pt-md pb-lg",
  "side-by-side": "flex flex-col justify-center border-l-2 border-rule p-lg",
  responsive:
    "border-b-2 border-rule px-gutter pt-md pb-lg min-[56.25rem]:flex min-[56.25rem]:flex-col min-[56.25rem]:justify-center min-[56.25rem]:border-b-0 min-[56.25rem]:border-l-2 min-[56.25rem]:p-lg",
};
const MAP = { stacked: "", "side-by-side": "h-full", responsive: "min-[56.25rem]:h-full" };

export function FindUs({
  contact,
  walk,
  directionsHref,
  map,
  layout = "responsive",
  className,
}: FindUsProps) {
  const heading = useId();
  return (
    <section
      id="find"
      aria-labelledby={heading}
      data-region="find-us"
      className={cn("bg-map-ground", SECTION[layout], className)}
    >
      <StreetMap {...map} size={layout === "stacked" ? "phone" : "wide"} className={MAP[layout]} />
      <div data-region="find-us-walk" className={cn("bg-surface", WALK[layout])}>
        <h2 id={heading} className="sr-only">
          Find us
        </h2>
        <p className="font-display text-title-lg">{contact.address}</p>
        <p className="mt-xs max-w-measure">{walk}</p>
        <div className="mt-md flex flex-wrap gap-xs">
          <Button asChild variant="primary">
            <a href={directionsHref} target="_blank" rel="noopener noreferrer">
              Get directions<span className="sr-only"> (opens in a new tab)</span>
            </a>
          </Button>
        </div>
      </div>
    </section>
  );
}
