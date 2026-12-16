// components.json StreetMap: the static map illustration (no map library, no tiles). Fills only
// the map colour tokens; the labels and the title come in as props.
import { useId } from "react";

import { cn } from "@/lib/utils";

export interface StreetMapProps {
  /** The walk in words, the map's accessible name. */
  title: string;
  station: string;
  street: string;
  shop: string;
  walk: string;
  /** "phone": full width, height from the aspect ratio. "wide": fills its column's height. */
  size?: "phone" | "wide";
  className?: string;
}

export function StreetMap({ title, station, street, shop, walk, size = "phone", className }: StreetMapProps) {
  const titleId = useId();
  const label = "font-body font-bold fill-map-label";
  return (
    <svg
      viewBox="0 0 640 320"
      role="img"
      aria-labelledby={titleId}
      data-region="find-us-map"
      className={cn("block w-full", size === "wide" ? "h-full" : "h-auto", className)}
    >
      <title id={titleId}>{title}</title>
      <rect width="640" height="320" className="fill-map-ground" />
      <path d="M0 282 C160 262 300 306 460 286 S640 274 640 274 V320 H0Z" className="fill-map-water" />
      <rect x="0" y="34" width="640" height="14" className="fill-map-rail" />
      <rect
        x="48"
        y="62"
        width="200"
        height="58"
        rx="6"
        strokeWidth={2}
        className="fill-map-block stroke-map-line"
      />
      <text x="148" y="100" textAnchor="middle" fontSize={24} className={label}>
        {station}
      </text>
      <path d="M0 196 H640" strokeWidth={40} className="stroke-map-road" />
      <path d="M148 120 V196" strokeWidth={28} className="stroke-map-road" />
      <text
        x="560"
        y="204"
        textAnchor="middle"
        fontSize={19}
        className={cn(label, "tracking-[0.06em] uppercase")}
      >
        {street}
      </text>
      <rect x="262" y="228" width="86" height="40" className="fill-map-block" />
      <rect x="364" y="228" width="110" height="40" className="fill-map-block" />
      <rect x="490" y="228" width="130" height="40" className="fill-map-block" />
      <rect x="262" y="124" width="70" height="48" className="fill-map-block" />
      <rect x="530" y="124" width="90" height="48" className="fill-map-block" />
      <path
        d="M148 126 V196 H424"
        fill="none"
        strokeWidth={6}
        strokeLinecap="round"
        strokeDasharray="1 13"
        className="stroke-map-route"
      />
      <rect x="352" y="124" width="150" height="48" rx="4" className="fill-map-shop" />
      <text
        x="427"
        y="155"
        textAnchor="middle"
        fontSize={24}
        className="fill-map-on-shop font-body font-bold"
      >
        {shop}
      </text>
      <circle cx="427" cy="196" r="11" strokeWidth={4} className="fill-map-pin stroke-map-ground" />
      <text x="196" y="250" fontSize={19} className={cn(label, "tracking-[0.06em]")}>
        {walk}
      </text>
    </svg>
  );
}
