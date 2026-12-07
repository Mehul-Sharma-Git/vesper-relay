---
name: storybook-components
description: Use when building the components job (J_COMPONENTS) or adding or changing a component from components.json, with its Storybook stories and component tests.
---

# Storybook components

The components job (`J_COMPONENTS`) runs before any page. It builds every
component in `plan/design/components.json`, each variant, size and state,
and shows each as a Storybook story. The designer reviews those stories
from screenshots before a page job starts, so a page only composes
components the designer has already seen.

## One story per state

- One `*.stories.tsx` file next to each component, in Component Story
  Format. The story `title` ends in the component's name from
  `components.json` (`title: "Components/Stock Chart"` for `StockChart`).
- One story per state the inventory lists, named after it (`Hover`,
  `Focus`, `Disabled`, `Loading`, `Empty`, `Error`), plus one per variant
  and size. A `Default` story covers the `default` state. Show a state
  with real props; for hover, focus and active use `parameters.pseudo`
  (the pseudo-states addon) when the approved spec lists it, else a prop
  the component already has. Never a story-only CSS class.
- Use the real content from `plan/design.json` (long labels, an empty
  list, an error message), not lorem ipsum.
- Load the generated theme in `.storybook/preview.ts` (import the
  Tailwind entry) and provide a light and dark switch that sets the
  same class or `prefers-color-scheme` the app uses, so stories render
  with the approved tokens in both themes.
- A component that needs the store or the router gets them from a
  decorator with a mock store or `MemoryRouter`; a component that fetches
  gets its data as props, or through Mock Service Worker handlers when the
  approved spec lists it, never from a live API.

## The DESIGN_STORIES gate

The project's `build-storybook` script (`storybook build`) writes a
static build to `storybook-static/`. The DESIGN_STORIES gate builds it,
checks that every component and every state in `components.json` has a
story, opens each story at each approved width, light and dark, fails on
a story that does not render or has an axe-core violation, and saves a
screenshot of each for the designer. Run it yourself before finishing
(`.vesper-gates/`), and open the screenshots.

## Dependencies

Build each component from packages the components decision approves: its
`packages` in `plan/planning.json` covers the registry dependencies of every
entry in `components.json` (shadcn's `@radix-ui/react-*`, `lucide-react`,
Kokonut's and Bklit's, `react-aria-components`). A component that needs a
package the decision lacks goes to the planner as a question; the runner
sends back a candidate with any unapproved direct dependency.

## Tests

Write component tests with Vitest and Testing Library beside each
component: render each state through its story (`composeStories` from
`@storybook/react`), query by role and label, and assert behaviour
(keyboard use, disabled controls that do nothing, error text linked to
its field). Interaction tests in a story's `play` function are a plus,
not a substitute.
