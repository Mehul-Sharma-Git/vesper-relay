// The shapes of the bakery's data. src/content/bakery.ts (J_PAGE) exports its data with these
// types, and the components in src/components take them as props; no component writes the data.

/** One day of the week, Monday first. `open` and `close` are 'H:MM' strings, or null for a day
 * the bakery is closed. */
export interface WeekDay {
  /** The full name, as shown in the hours table: "Thursday". */
  name: string;
  /** The abbreviation, as shown in the week strip and the footer: "Thu". */
  short: string;
  open: string | null;
  close: string | null;
}

/** A celebration-cake size. */
export interface CakeSize {
  /** The radio value, also the size in inches: "8". */
  value: string;
  /** The visible name: "8-inch". */
  label: string;
  /** The starting price as shown after "from", with its currency sign. */
  price: string;
  /** How many it serves, shown as "serves {serves}" when present: "14–18". */
  serves?: string;
}

/** A celebration-cake flavour. */
export interface Flavour {
  /** The radio value. */
  value: string;
  /** The visible name, as written in the content module. */
  label: string;
}

export interface Contact {
  /** The phone number as shown, with its spaces. */
  phone: string;
  /** The phone link, with its scheme: "tel:+44…". */
  phoneHref: string;
  email: string;
  /** The street address on one line. */
  address: string;
}

/** The open-now status J_PAGE computes from the visitor's clock. It renders as
 * "{headline}, {detail}", wrapping only after the comma: "Open now, until {close}". */
export interface OpeningStatus {
  open: boolean;
  /** Before the comma: "Open now", "Closed now", "Closed today". */
  headline: string;
  /** After the comma: "until {close}", "opens Tuesday {open}". */
  detail: string;
}

/** One bake on the shelf. */
export interface Bake {
  name: string;
  descriptor: string;
}

/** A group of bakes: "Loaves" with its descriptor "sourdough, long-fermented". */
export interface BakeCategory {
  /** A stable id, for keys and data-region names: "loaves". */
  id: string;
  title: string;
  descriptor: string;
  items: Bake[];
}
