---
title: Component map - what fits where, from which source
tags: [design, components, shadcn, kokonut, bklit, react aria, licence, accessibility]
last_checked: 2026-12-05
sources: [https://ui.shadcn.com/llms.txt, https://ui.shadcn.com/docs/mcp, https://ui.shadcn.com/docs/directory, https://kokonutui.com/llms.txt, https://kokonutui.com/docs/mcp, https://github.com/kokonut-labs/kokonutui, https://github.com/bklit/bklit-ui, https://react-spectrum.adobe.com/react-aria/components.html]
licence: Our own words; component names and install commands are facts from the listed sources. shadcn/ui, Kokonut UI (free components) and Bklit UI charts are MIT; React Aria is Apache-2.0. Kokonut UI Pro, Bklit Studio and Motion+ are paid or proprietary and excluded.
---
# Component map

For each UI job, the first source to reach for, how to install it, and what to check. Every
component, whatever its source, is restyled from the designer's tokens; nothing ships with its
stock look (AP-03). Record each choice in `components.json` with its source: `shadcn`,
`kokonut`, `bklit`, `react-aria` or `custom` (P4-T2).

## Sources and how to install them

- shadcn/ui: accessible base components copied into the project as source. Add one with
  `npx shadcn@latest add <name>` (for example `add dialog`). The shadcn MCP
  (`npx shadcn@latest mcp`) browses, searches and installs from any shadcn-compatible registry;
  the designer uses it inside the sandbox (P4-T2).
- Kokonut UI (`@kokonutui`): about a hundred free animated and marketing components on shadcn,
  Tailwind and Motion. Register the namespace in `components.json`
  (`"registries": { "@kokonutui": "https://kokonutui.com/r/{name}.json" }`), then
  `npx shadcn@latest add @kokonutui/<name>`. Files land in `components/kokonutui/`.
- Bklit UI (`@bklit`): the chart library in data-viz.md, `npx shadcn@latest add @bklit/<chart>`.
- React Aria (`react-aria-components`): unstyled, thoroughly accessible widgets for the complex
  cases (date and time fields, comboboxes with async loading, drag and drop, grid lists, tree,
  table with keyboard navigation). Style them with Tailwind from the tokens.
- Custom: build it when no source fits the job, when the stock component would need to be
  rewritten anyway, or when it is the brand's signature element. Custom components still meet
  the same accessibility rules.

Review every installed file like code the team wrote: it is copied into the project, so its bugs
and its licence come with it.

## What fits where

| UI job | Source | Item | Accessibility notes |
| --- | --- | --- | --- |
| Buttons, links styled as buttons | shadcn | `button`, `button-group` | Visible focus ring from tokens; icon-only buttons need an `aria-label` |
| Text, email, number fields | shadcn | `field`, `input`, `input-group`, `label`, `textarea` | Label always visible and linked; errors linked with `aria-describedby` |
| One-time codes | shadcn | `input-otp` | `autocomplete="one-time-code"` |
| Choice from a few options | shadcn | `radio-group`, `checkbox`, `switch`, `toggle-group` | Switch only for settings that apply at once |
| Choice from many options | shadcn `select`, `native-select`; `combobox` for search | | Native select on phones is often best |
| Async search and select, tags | react-aria | `ComboBox`, `TagGroup` | Announces result counts and selection |
| Dates and times | shadcn `calendar`, `date-picker`; react-aria `DateField`, `DateRangePicker` for keyboard entry | | Typing a date must work, not only a calendar |
| Dialogs and confirmation | shadcn | `dialog`, `alert-dialog` | Focus trapped and returned; destructive confirm names the consequence |
| Side panels | shadcn | `sheet`, `drawer` (phones) | Same focus rules as dialogs |
| Menus | shadcn | `dropdown-menu`, `context-menu`, `menubar` | Arrow-key navigation built in |
| Command palette | shadcn `command`, or Kokonut `command-palette` | | Shortcut shown; works without a mouse |
| Navigation | shadcn | `navigation-menu`, `sidebar`, `breadcrumb`, `tabs`, `pagination` | Current page marked with `aria-current` |
| Tooltips and hints | shadcn | `tooltip`, `hover-card`, `popover` | Never the only place important text lives; works on focus |
| Feedback | shadcn `sonner` (toasts), `alert`, `progress`, `spinner`, `skeleton`, `empty`; Kokonut `promise-toast`, `inline-alert`, `save-status` | | Status messages use a live region |
| Tables | shadcn `table`, `data-table`; react-aria `Table` for full keyboard grids | | Header cells, sortable columns announce their state |
| Cards and layout | shadcn | `card`, `separator`, `scroll-area`, `resizable`, `aspect-ratio` | No nested cards (AP-05) |
| Collapsible content | shadcn | `accordion`, `collapsible` | Button triggers with `aria-expanded` |
| Avatars, badges, keyboard keys | shadcn | `avatar`, `badge`, `kbd` | Avatar images need a name as alt text |
| Carousels | shadcn | `carousel` | Pause control, no autoplay under reduced motion |
| Charts | bklit | `@bklit/<chart>`; shadcn `chart` for simple cases | Text alternative and data table (data-viz.md) |
| AI chat, prompt input, tool calls | kokonut | `ai-input-search`, `ai-tool-calls`, `ai-tool-approval`, `ai-state-loading`, `ai-text-loading` | Check each: Kokonut publishes no accessibility statement |
| Marketing text effects | kokonut | `typing-text`, `dynamic-text`, `marker-text`, `split-flap-text` | Text must be in the DOM for screen readers; reduced-motion fallback |
| Expressive buttons | kokonut | `hold-button`, `slide-text-button`, `slide-to-confirm`, `magnet-button` | Hold and slide need a keyboard alternative |
| Rich pickers | kokonut | `file-upload`, `avatar-picker`, `wheel-picker`, `slot-picker`, `amount-pad`, `signature-pad` | Test with keyboard and screen reader before choosing |
| Animated backgrounds | kokonut | `dot-field`, `background-paths`, `topo-background` | Decorative only; stop under reduced motion; watch contrast |
| Drag and drop, reordering | react-aria | `useDragAndDrop` with `GridList` or `ListBox` | Keyboard and screen reader reordering built in |
| Brand signature element | custom | | Same rules as everything else |

Kokonut item names are slugs from its registry at the last check; confirm one exists in
`https://kokonutui.com/r/registry.json` before planning around it.

## Licence check

shadcn/ui, Kokonut UI's free components and Bklit UI's chart packages are MIT; keep their licence
notices in the copied files and list them in the project's third-party notices. React Aria is
Apache-2.0. Excluded and never copied: Kokonut UI Pro (paid components such as its slash command
menu, image generation card, several heroes, and its full templates), Bklit Studio (proprietary,
`packages/studio` and the hosted studio) and Motion+ (paid examples and tools). If a registry item
does not state its licence, do not use it.

## Accessibility check for any third-party component

Before choosing it: it is reachable and operable with the keyboard alone in a sensible order;
focus is visible; it has an accessible name and role; state changes are announced; it works at
200 percent zoom and at 375 px; its motion stops under reduced motion; its colours come from
tokens and meet contrast in both themes. Kokonut and Bklit publish no accessibility statements,
so the designer checks each item; shadcn components built on Radix or Base UI primitives and
React Aria components start from a strong baseline but still need the check after restyling.
