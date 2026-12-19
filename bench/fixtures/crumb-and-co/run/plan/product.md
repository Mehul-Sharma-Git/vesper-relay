# Product: Crumb & Co. landing page

## User and journey
A neighbour or a visitor to the area finds Crumb & Co., a small independent bakery, from a
search or a shared link, usually on a phone. In under a minute they want to know: what the
bakery bakes (and whether it is the kind of place they want), whether it is open now or when it
opens, where it is and how to get there, and, for some, how to order a celebration cake for a
date two or more weeks away. They leave by walking over, calling, or sending a cake enquiry.

## Content (representative; the owner will replace names and numbers before going live)
- Name: Crumb & Co. Tagline: "Bread, buns and cakes, baked on Alder Lane since 2014."
- Bakes: sourdough loaves (country white, seeded rye, spelt), morning buns and laminated pastry
  (cardamom bun, almond croissant, pain au chocolat), seasonal tarts and slices, and whole cakes
  to order. Daily bakes sell out; the page says so.
- Opening hours: Tue–Fri 7:30–16:00, Sat 8:00–15:00, Sun 8:00–13:00, closed Monday. Bank holidays
  vary (a single note line).
- Where: 14 Alder Lane, Riverside (a fictional address), two minutes from Riverside station;
  a static map image or illustration with a link to open directions in the visitor's own map app.
- Contact: phone 01632 960 418 (a reserved fictional number), email hello@crumbandco.example.
- Celebration cakes: three steps (choose a size and flavour, tell us the date and message,
  confirm and pay a deposit in the shop or by phone); at least 10 days' notice; sizes 6", 8" and
  10" with starting prices; flavours; an enquiry by email (a prefilled `mailto:` link) or phone.

## Scope
- One page, sections in this order of need: who and what (hero), today's bakes, hours (with
  today highlighted from the visitor's own clock, the full week always visible), where to find
  us, celebration cakes and how to order, footer with contact.
- Works from 320 px wide; light and dark themes; accessible (WCAG 2.2 AA).
- Fast on a phone: static HTML, JavaScript only where an interaction needs it.

## Excluded
Online ordering or payment, a cake order form that posts anywhere, accounts, a CMS, a blog,
analytics or cookies, live stock levels, multiple languages, real photos (illustrations or
licensed placeholders until the owner supplies photos).

## Delivery target
An Astro static site (`pnpm build` writes `dist/`), exported to a new folder, with a GitHub
Actions CI file that runs the same commands as the plan's command gates (theme, types, format, build,
Storybook); the behaviour and design gates (G_SITE, DESIGN_*) run in Vesper, not in the project's CI. Hosting is the owner's decision
in the recommended set.
