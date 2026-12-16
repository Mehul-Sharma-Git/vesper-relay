# Design handoff: Crumb & Co. (P4-G)

The look, composition and layout are the designer's chosen direction (plan/design.json,
plan/design/screens/, tokens.json, components.json, motion.json). This file keeps what does not
change with the direction.

## Reading order (what a visitor needs first)
1. Who and what: the name, the tagline and what is baked, with a way to jump to hours and to cakes.
2. Open now or not, and today's hours; the full week always visible.
3. Today's bakes (they sell out; the page says so).
4. Where to find us: the address, the walk from the station, a static map illustration, and
   "Get directions" (opens the visitor's map app in a new tab).
5. Celebration cakes: three steps, sizes and starting prices, flavours, at least 10 days' notice,
   "Email us about a cake" (a `mailto:` prefilled from the chosen size and flavour) and "Call us".
6. Footer: phone (`tel:`), email, address, hours summary.

## Controls
- Skip link to the main content; section links in the header jump to Hours, Find us and Cakes on phones; from 900 px, where the rail keeps the whole week in view, Bakes replaces Hours (designer, round 2).
- Hours: a list or table with each day's hours; today marked with text ("Today"), not colour alone;
  the status line says "Open now, until 16:00", "Closed now, opens today at 7:30" (before opening),
  "Closed now, opens Friday 7:30" (after closing) or "Closed today, opens Tuesday 7:30" (closed all day);
  on a phone it wraps only after the comma (designer, round 2).
- Cake enquiry: size and flavour choices are native radio groups with visible labels; the email
  link's subject and body update to match; with JavaScript off, a plain email link shows.

## States
- JavaScript off (also the server render before hydration): every section readable; no "open now" line
  (the phone strip shows an "Opening hours" link and Call); no Today mark; size and flavour radios still
  shown; a plain email link with the hint "Put the size, flavour, date and message in your email."; the
  dark theme still follows the system setting (the .dark variables also under
  `@media (prefers-color-scheme: dark)`) (designer, round 2).
- The cake enquiry opens with 8-inch and lemon and elderflower chosen, as in the direction the owner picked.
- Today's hours with the bakery closed all day (Monday): "Closed today, opens Tuesday 7:30".
- Long content: a bake or flavour name of 40 characters wraps without overflow at 320 px.
- Images that fail to load keep their space and alt text.

## Accessibility
WCAG 2.2 AA: contrast in light and dark, visible focus, 44 px touch targets, landmarks and one h1,
reduced motion honoured (motion.json), no horizontal scroll from 320 px, text resizes to 200%; the sticky
phone strip never covers a focused element or a jump target (scroll-padding, WCAG 2.4.11); the page
language is en-GB (designer, round 2).
