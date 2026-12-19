// The one place the bakery's data is written: the week's hours, the bakes, the cake sizes,
// prices and flavours, and the contact details. The pages and the islands pass it to the
// components as props; change a name, a price or an hour here and the whole site follows.
// Representative content (product.md): the owner replaces it before going live.
import type { BakeCategory, CakeSize, Contact, Flavour, WeekDay } from "@/lib/bakery-types";

/** Monday first, seven days. `open` and `close` are 'H:MM' in the bakery's time zone. */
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

export const site = {
  /** The bakery's name, as written in the cake email's greeting. */
  name: "Crumb & Co.",
  title: "Crumb & Co. · Bakery on Alder Lane, Riverside",
  description:
    "Crumb & Co. bakes sourdough loaves, morning buns, pastry, seasonal tarts and celebration cakes on Alder Lane, Riverside. Opening hours, how to find us and how to order a cake.",
  /** The h1 and the footer line. */
  tagline: "Bread, buns and cakes, baked on Alder Lane since 2014.",
  lead: "Sourdough loaves, morning buns and pastry, seasonal tarts, and whole cakes to order.",
};

export const findUs = {
  /** The walk from the station in one sentence (the landing page). */
  walk: "Two minutes from Riverside station: out of the main exit, turn left onto Alder Lane, and we are at number 14, opposite the post box.",
  /** The walk in one line (the 404 page). */
  walkShort: "Two minutes from Riverside station.",
  /** OpenStreetMap's directions page: opens in the visitor's browser or map app, no tiles loaded here. */
  directionsHref: "https://www.openstreetmap.org/directions?to=51.5000%2C-0.1000",
  map: {
    title:
      "Map: from Riverside station, left along Alder Lane to Crumb & Co. at number 14, about two minutes on foot.",
    station: "Riverside stn",
    street: "Alder Lane",
    shop: "Crumb & Co.",
    walk: "2 min walk",
  },
};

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
      { name: "Rhubarb and blood orange frangipane tart", descriptor: "by the slice or whole" },
      { name: "Clementine and almond slice", descriptor: "gluten-free" },
    ],
  },
];

export const cakeSizes: CakeSize[] = [
  { value: "6", label: "6-inch", price: "£32", serves: "8–10" },
  { value: "8", label: "8-inch", price: "£44", serves: "14–18" },
  { value: "10", label: "10-inch", price: "£60", serves: "22–28" },
];

/** The values are ids; the email names a flavour by its label. */
export const flavours: Flavour[] = [
  { value: "vanilla-raspberry", label: "Vanilla and raspberry" },
  { value: "chocolate-salted-caramel", label: "Chocolate and salted caramel" },
  { value: "lemon-elderflower", label: "Lemon and elderflower" },
  { value: "carrot-walnut", label: "Carrot and walnut" },
];

/** The choice the cake enquiry opens with (the owner's decision D5). */
export const cakeDefaults = { size: "8", flavour: "lemon-elderflower" };
