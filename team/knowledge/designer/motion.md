---
title: Motion - durations, easing, patterns, reduced motion and performance
tags: [design, motion, animation, easing, reduced motion, performance]
last_checked: 2026-12-05
sources: [https://m3.material.io/styles/motion/easing-and-duration, https://www.w3.org/WAI/WCAG22/Understanding/animation-from-interactions.html, https://www.w3.org/WAI/WCAG22/Understanding/pause-stop-hide.html, https://web.dev/articles/animations-guide, https://motion.dev/docs/react-accessibility]
licence: Our own words; no third-party text quoted.
---
# Motion

Motion explains change: where something came from, where it went, what caused it and what can
be done next. Every animation in `motion.json` names its job; an animation without a job is
removed.

## Durations by purpose

| Purpose | Duration |
| --- | --- |
| Feedback on a press, toggle or hover | 80 to 150 ms |
| Small element entering or leaving (tooltip, menu, toast) | 150 to 250 ms |
| Larger element or overlay (dialog, drawer, sheet) | 250 to 400 ms |
| Page or view transition, shared element moving across the screen | 300 to 500 ms |
| Decorative or storytelling sequence on a marketing page | up to about 1 s in total |

Exits are faster than entrances (about two thirds of the time), because the person has already
decided to move on. Larger distances need slightly longer durations; on a phone, distances are
shorter, so durations can be shorter too. Anything an interaction waits on must finish in under
about 400 ms; never make a person wait for an animation before they can act.

## Easing by purpose

- Entering: decelerate (ease-out); the element arrives fast and settles.
- Leaving: accelerate (ease-in); it gathers speed and is gone.
- Moving or resizing on screen: ease-in-out, or a spring.
- Following a gesture (drag, swipe, pull): a spring that keeps the gesture's velocity, so the
  element does not jump when the finger lets go.
- Never linear for movement; linear only for continuous things such as a progress bar or a
  spinner.

Define three or four named easings in `tokens.json` (`motion-ease-enter`, `motion-ease-exit`,
`motion-ease-move`, a spring) and reuse them everywhere; mixing many curves reads as noise.

## Patterns

- Enter and exit: fade plus a short move (8 to 24 px) or a small scale (0.96 to 1) from the
  direction of the cause: a menu grows from its button, a toast slides from its edge. Lists add
  items with a short stagger (20 to 40 ms per item, capped so the last one starts within 200 ms).
- Layout: when items reorder, filter or expand, animate their position and size so the eye can
  follow; animate with transforms (FLIP technique), not by animating width, height or top.
- Shared element: an item that opens into a detail view moves and scales into place, so the
  person keeps track of what they opened.
- Scroll: scroll-triggered reveals play once and are subtle; scroll-linked effects (progress, a
  parallax layer) are reserved for storytelling pages. Never hijack scrolling speed or direction.
- Feedback: a press scales down slightly (0.97), a success state changes icon and colour,
  an error shakes no more than once and always comes with a message.

## When not to animate

Do not animate anything a person uses many times an hour (table rows, inline edits, keyboard
navigation); do not animate text a person is trying to read; do not delay content with
entrance animations on product screens; do not loop decoration in the corner of the eye; do not
animate on hover what cannot be clicked (AP-18). Things that move, blink or scroll on their own
for more than 5 seconds need a way to pause them (WCAG 2.2.2).

## Reduced motion

Respect `prefers-reduced-motion: reduce` everywhere. Under it: replace movement, scaling,
parallax and zoom with an opacity fade or an instant change; stop auto-playing video and
carousels; keep short colour and opacity transitions that explain state. Animation triggered by
an interaction must be removable (WCAG 2.3.3, level AAA, which Vesper adopts for motion). Every
entry in `motion.json` names its reduced-motion fallback; the design gate (P4-T3) fails a page
that still runs non-fallback animations under the setting.

## Performance

Animate only `transform` and `opacity`: the browser composites them without recomputing layout
or repainting. Animating width, height, top, left, margin or box-shadow forces layout or paint on
every frame and drops frames on phones. Use `will-change: transform` only on elements about to
move and remove it afterwards; too many layers cost memory. Do not read layout (offsetWidth,
getBoundingClientRect) between writes in a loop. Large blurred elements and backdrop filters are
expensive to repaint (AP-10). Animations must not hurt Interaction to Next Paint: keep work
inside input handlers short and start animations after the state update. Test on a throttled
phone profile, not only on a fast laptop.
