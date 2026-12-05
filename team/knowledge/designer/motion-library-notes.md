---
title: Motion library notes - Motion for React and Anime.js v4
tags: [design, motion, animation, react, motion library, animejs, migration]
last_checked: 2026-12-05
sources: [https://motion.dev/docs/react, https://motion.dev/docs/react-animate-presence, https://motion.dev/docs/react-layout-animations, https://motion.dev/docs/react-accessibility, https://motion.dev/docs/react-lazy-motion, https://motion.dev/docs/ai-kit, https://animejs.com/documentation/, https://github.com/juliangarnier/anime/wiki/Migrating-from-v3-to-v4]
licence: Our own words; no third-party text quoted. Motion core and its AI Kit skill are MIT; Anime.js is MIT. Motion+ material (premium examples, Performance Doctor, transition editor) is excluded.
---
# Motion library notes

The default stack uses Motion for React transitions and Anime.js for timelines, SVG and scroll
sequences (see 00-context, default stack). These notes hold the API facts models most often get
wrong. Timing and easing choices come from motion.md.

## Motion for React: package and import

Motion for React is the library formerly called Framer Motion. Install the `motion` package and
import from `motion/react` (`import { motion, AnimatePresence } from "motion/react"`); code that
imports from `framer-motion` is the old package name. It needs React 18.2 or newer. Any HTML or
SVG element becomes animatable as `motion.div`, `motion.li`, `motion.svg` and so on.

## Motion for React: the core API

- `initial`, `animate` and `exit` take values, keyframe arrays or variant names. `initial={false}`
  skips the entrance on first render.
- Variants (`variants={{ hidden: {...}, shown: {...} }}`) pass down to children; orchestrate with
  `transition.when` ("beforeChildren"), `delayChildren` and `stagger()`.
- Gestures: `whileHover`, `whileTap`, `whileFocus`, `whileDrag`, `whileInView`; with
  `viewport={{ once: true }}` an in-view reveal plays once.
- `AnimatePresence` keeps a leaving child mounted until its `exit` finishes. Children need stable
  unique `key`s. `mode="sync"` (default) runs enter and exit together, `mode="wait"` waits for the
  exit before the enter (one child at a time, for swapping views), `mode="popLayout"` takes the
  leaving element out of flow so siblings can move with `layout`.
- Layout: the `layout` prop animates size and position changes after a re-render using transforms;
  `layoutId` makes two elements in different places one shared element (tabs underline, card to
  detail). Wrap separately rendered siblings in `LayoutGroup`. Change layout through style or
  class names, not through `animate`.
- Scroll: `useScroll` gives `scrollYProgress` (0 to 1) for a page or a target with `offset`;
  `useTransform` maps it to another range; `useSpring` smooths it.
- Transitions: physical values (x, scale) default to a spring, visual values (opacity, colour) to
  a tween. A duration-based spring is `{ type: "spring", visualDuration: 0.3, bounce: 0.2 }`;
  setting `stiffness`, `damping` or `mass` overrides `bounce` and `duration`.

## Motion for React: reduced motion and size

Wrap the app in `<MotionConfig reducedMotion="user">`: under the OS setting Motion then turns off
transform and layout animations and keeps opacity and colour transitions. The default is
`"never"`, which ignores the setting, so this wrapper is required in every Vesper frontend. Use
`useReducedMotion()` for bespoke fallbacks (turn parallax off, stop autoplay video). For bundle
size use `LazyMotion` with `domAnimation` and the `m` components from `motion/react-m`: about
5 KB initially instead of about 33 KB for the full `motion` component.

## Motion for React: performance

Motion runs animations on the browser's Web Animations API where it can, and falls back to
JavaScript for springs, interruptions and gestures. Transforms (`x`, `y`, `scale`, `rotate`)
and opacity are cheap; animating a CSS variable repaints every frame, so drive it with a motion
value instead. Layout animations already use transforms; avoid changing `border` widths during
them (use padding).

## Motion AI Kit

`npx motion-ai` installs a `/motion` skill (MIT) and a free MCP server that searches current
Motion docs and example metadata; the designer gets it inside the sandbox (P4-T2). The `--plus`
mode connects Motion+ (paid): spring generation, MotionScore audits, the transition editor and
premium examples. Vesper does not use Motion+ material.

## Anime.js v4: what changed from v3

Models mostly know v3. Write v4 code from these rules and the v4 docs, not from memory:

- No default export: `import { animate, createTimeline, stagger, utils, svg } from "animejs"`.
  Subpath imports exist too (`animejs/timeline`, `animejs/draggable`, `animejs/scope`).
- `anime({ targets: ".box", translateX: 250 })` becomes `animate(".box", { translateX: 250 })`;
  the targets are the first argument.
- Easing is `ease`, without the `ease` prefix: `easing: "easeOutQuad"` becomes `ease: "outQuad"`;
  the default ease is `"out(2)"`.
- A property object uses `to` instead of `value`: `opacity: { to: 1, duration: 250 }`.
- `direction: "reverse"` becomes `reversed: true`; `direction: "alternate"` becomes
  `alternate: true`; `loop: 1` now means one repeat (two plays); `endDelay` becomes `loopDelay`.
- Callbacks gain an `on` prefix: `onBegin`, `onUpdate`, `onComplete`, `onLoop`; `change` becomes
  `onRender`. `.finished.then()` becomes `.then()` on the animation.
- `anime.timeline()` becomes `createTimeline({ defaults: { ease: "outQuad", duration: 250 } })`.
- Helpers move to `utils`: `utils.set`, `utils.get`, `utils.remove`, `utils.random`;
  `round: 100` becomes `modifier: utils.round(2)` (decimal places).
- SVG helpers move to `svg`: `svg.createMotionPath(path)`, `svg.createDrawable(path)` animated
  with `draw: "0 1"`, and `svg.morphTo(otherPath)` for shape morphs.
- Springs are not an easing string any more: the migration guide shows
  `createSpring({ mass, stiffness, damping, velocity })` and the current docs a `spring` easing in
  `animejs/easings/spring`; check which one the installed version exports.

## Anime.js v4: timelines, stagger and scroll

`timeline.add(targets, params, position)` chains; the position is a time in ms, a label set with
`.label("name", time)`, a relative offset (`"+=100"`, `"-=100"`), or `"<"` (when the previous
child ends) and `"<<"` (when it starts), which can be combined with an offset. `stagger(50)`
staggers delays; its options include `start`, `from` (an index, "first", "center", "last"),
`reversed`, `ease` and `grid` with `axis` for two-dimensional grids. `onScroll({ target,
container })` passed as `autoplay` ties an animation or timeline to scrolling, with `onEnter`,
`onLeave` and sync options for scrubbing.

## Anime.js v4: in React, and reduced motion

Create animations inside a scope and revert it on unmount:
`useEffect(() => { scope.current = createScope({ root }).add(() => { ... }); return () =>
scope.current.revert(); }, [])`. A scope takes named media queries, for example
`createScope({ mediaQueries: { reduceMotion: "(prefers-reduced-motion)" } })`, and its callback
reads `self.matches.reduceMotion` to set durations to 0 or skip movement. Every Anime.js sequence
in a Vesper frontend must do this; the reduced-motion gate (P4-T3) checks it.
