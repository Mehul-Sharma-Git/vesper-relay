// components.json SectionNav: Hours, Find us, Cakes below 900 px; Bakes, Find us, Cakes from 900 px,
// where the rail keeps the week in view. The targets get scroll-padding (global.css) so the sticky
// strip never covers them.

export interface SectionNavProps {
  /** "responsive" switches at 900 px; "narrow" and "wide" fix the variant. */
  variant?: "responsive" | "narrow" | "wide";
  className?: string;
}

// From 900 px the Hours item is invisible and out of the flow rather than display:none, so it is
// out of the tab order and the accessibility tree and its link text reads as empty (J_PAGE).
const NARROW_ONLY = {
  responsive: "min-[56.25rem]:invisible min-[56.25rem]:absolute",
  narrow: "",
  wide: "hidden",
};
const WIDE_ONLY = { responsive: "hidden min-[56.25rem]:list-item", narrow: "hidden", wide: "" };

const link =
  "inline-flex min-h-control items-center px-xs font-bold text-foreground no-underline hov:underline";

export function SectionNav({ variant = "responsive", className }: SectionNavProps) {
  return (
    <nav aria-label="Sections" data-region="header-nav" className={className}>
      <ul className="-mx-xs my-0 flex list-none p-0">
        <li className={NARROW_ONLY[variant]}>
          <a className={link} href="#hours">
            Hours
          </a>
        </li>
        <li className={WIDE_ONLY[variant]}>
          <a className={link} href="#bakes">
            Bakes
          </a>
        </li>
        <li>
          <a className={link} href="#find">
            Find us
          </a>
        </li>
        <li>
          <a className={link} href="#cakes">
            Cakes
          </a>
        </li>
      </ul>
    </nav>
  );
}
