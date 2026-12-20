// Representative data the stories share (product.md's content). A story file, so the times,
// prices and contact details stay out of the components; it exports no stories itself.
import type { Meta } from "@storybook/react-vite";

import type { BakeCategory, CakeSize, Contact, Flavour, OpeningStatus, WeekDay } from "@/lib/bakery-types";

export default {
  title: "Story data",
  excludeStories: /.*/,
} satisfies Meta;

export const week: WeekDay[] = [
  { name: "Monday", short: "Mon", open: null, close: null },
  { name: "Tuesday", short: "Tue", open: "7:30", close: "16:00" },
  { name: "Wednesday", short: "Wed", open: "7:30", close: "16:00" },
  { name: "Thursday", short: "Thu", open: "7:30", close: "16:00" },
  { name: "Friday", short: "Fri", open: "7:30", close: "16:00" },
  { name: "Saturday", short: "Sat", open: "8:00", close: "15:00" },
  { name: "Sunday", short: "Sun", open: "8:00", close: "13:00" },
];

export const contact: Contact = {
  phone: "01632 960 418",
  phoneHref: "tel:+441632960418",
  email: "hello@crumbandco.example",
  address: "14 Alder Lane, Riverside",
};

export const openStatus: OpeningStatus = { open: true, headline: "Open now", detail: "until 16:00" };
export const closedAllDay: OpeningStatus = {
  open: false,
  headline: "Closed today",
  detail: "opens Tuesday 7:30",
};
export const closedAfter: OpeningStatus = {
  open: false,
  headline: "Closed now",
  detail: "opens Friday 7:30",
};
export const closedBefore: OpeningStatus = {
  open: false,
  headline: "Closed now",
  detail: "opens today at 7:30",
};

export const sizes: CakeSize[] = [
  { value: "6", label: "6-inch", price: "£32", serves: "8–10" },
  { value: "8", label: "8-inch", price: "£44", serves: "14–18" },
  { value: "10", label: "10-inch", price: "£60", serves: "22–28" },
];

export const flavours: Flavour[] = [
  { value: "Vanilla and raspberry", label: "Vanilla and raspberry" },
  { value: "Chocolate and salted caramel", label: "Chocolate and salted caramel" },
  { value: "Lemon and elderflower", label: "Lemon and elderflower" },
  { value: "Carrot and walnut", label: "Carrot and walnut" },
];

/** 40 characters, the long-content case in design.md. */
export const longName = "Rhubarb and blood orange frangipane tart";

export const bakes: BakeCategory[] = [
  {
    id: "loaves",
    title: "Loaves",
    descriptor: "sourdough, long-fermented",
    items: [
      { name: "Country white", descriptor: "our everyday loaf, open crumb" },
      { name: "Seeded rye", descriptor: "sunflower, pumpkin and linseed" },
      { name: "Spelt", descriptor: "nutty, a little sweet" },
    ],
  },
  {
    id: "buns",
    title: "Buns & pastry",
    descriptor: "from 7:30",
    items: [
      { name: "Cardamom bun", descriptor: "knotted, sugar-crusted" },
      { name: "Almond croissant", descriptor: "twice-baked, frangipane" },
      { name: "Pain au chocolat", descriptor: "two bars of dark chocolate" },
    ],
  },
  {
    id: "tarts",
    title: "Tarts & slices",
    descriptor: "this season",
    items: [
      { name: longName, descriptor: "by the slice or whole" },
      { name: "Clementine and almond slice", descriptor: "gluten-free" },
    ],
  },
];

export const tagline = "Bread, buns and cakes, baked on Alder Lane since 2014.";
export const lead = "Sourdough loaves, morning buns and pastry, seasonal tarts, and whole cakes to order.";
export const walk =
  "Two minutes from Riverside station: out of the main exit, turn left onto Alder Lane, and we are at number 14, opposite the post box.";
export const shortWalk = "Two minutes from Riverside station.";
export const directionsHref = "https://www.openstreetmap.org/directions?to=51.5000%2C-0.1000";
export const map = {
  title:
    "Map: from Riverside station, left along Alder Lane to Crumb & Co. at number 14, about two minutes on foot.",
  station: "Riverside stn",
  street: "Alder Lane",
  shop: "Crumb & Co.",
  walk: "2 min walk",
};

/** Moves focus to the first element matching `selector` inside the story, so the story shows the
 * keyboard focus ring (focus by script, with no pointer use, matches :focus-visible). */
export function focusFirst(selector: string) {
  return async ({ canvasElement }: { canvasElement: HTMLElement }) => {
    canvasElement.querySelector<HTMLElement>(selector)?.focus();
  };
}

/** A page-width frame for stories of components that sit at 320 px. */
export const narrow = { maxWidth: "20rem" } as const;
