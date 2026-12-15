// Browser gates (P4-T3): accessibility, reduced motion, visual fidelity and the anti-pattern
// lint's `dom` rules; and (P4-T4) the components job's Storybook stories. Playwright and axe-core come from the project's node_modules, else from
// the sandbox image's global install; the gate runs with no network.
import { spawnSync } from "node:child_process";
import { mkdirSync, readFileSync, statSync, writeFileSync } from "node:fs";
import { createServer } from "node:http";
import type { AddressInfo } from "node:net";
import { createRequire } from "node:module";
import { dirname, extname, join, normalize, resolve, sep } from "node:path";
import type { Config, Rule } from "./source.ts";

const TYPES: Record<string, string> = {
  ".html": "text/html; charset=utf-8", ".htm": "text/html; charset=utf-8", ".css": "text/css",
  ".js": "text/javascript", ".mjs": "text/javascript", ".json": "application/json", ".svg": "image/svg+xml",
  ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif", ".webp": "image/webp",
  ".avif": "image/avif", ".ico": "image/x-icon", ".woff": "font/woff", ".woff2": "font/woff2", ".ttf": "font/ttf",
  ".otf": "font/otf", ".txt": "text/plain",
};
export const MOCKS = "/__vesper_mocks/";

/** A require() that finds a package in the project, then VESPER_DESIGN_MODULES, then the global install. */
export function load(name: string, root: string): any {
  const places = [join(root, "noop.js")];
  if (process.env.VESPER_DESIGN_MODULES) places.push(join(process.env.VESPER_DESIGN_MODULES, "..", "noop.js"));
  places.push(resolve(process.execPath, "..", "..", "lib", "noop.js"));
  for (const place of places) {
    try {
      const require = createRequire(place);
      return { module: require(name), path: require.resolve(name) };
    } catch {
      // try the next place
    }
  }
  throw new Error(`${name} is not installed: add it to the project's devDependencies, or run the gate in ` +
    "Vesper's sandbox image, which has it");
}

function file(base: string, urlPath: string): string | null {
  let decoded: string;
  try {
    decoded = decodeURIComponent(urlPath);
  } catch {
    return null; // a malformed escape is a 404, never a crash that would read as a failed gate
  }
  const local = normalize(join(base, decoded));
  if (local !== base && !local.startsWith(base.endsWith(sep) ? base : base + sep)) return null;
  for (const candidate of [local, join(local, "index.html"), local + ".html"]) {
    try {
      if (statSync(candidate).isFile()) return candidate;
    } catch {
      // not this one
    }
  }
  return null;
}

/** Serve the built site at / (a path without an extension falls back to index.html, as a
 * single-page app expects) and the approved mocks at /__vesper_mocks/. A file the site lacks is
 * looked up in `fallback` when one is given (the mocks gate: the package's design fonts first,
 * then the project). */
export async function serve(site: string, mocks: string, fallback: string | null = null): Promise<{ url: string; close: () => void }> {
  const server = createServer((request, response) => {
    const path = new URL(request.url ?? "/", "http://localhost").pathname;
    const isMock = path.startsWith(MOCKS);
    let found = isMock ? file(mocks, path.slice(MOCKS.length - 1)) : file(site, path) ?? (fallback ? file(fallback, path) : null);
    if (!found && !isMock && !extname(path)) found = file(site, "/index.html");
    if (!found) {
      response.writeHead(404).end("not found");
      return;
    }
    response.writeHead(200, { "content-type": TYPES[extname(found).toLowerCase()] ?? "application/octet-stream" });
    response.end(readFileSync(found));
  });
  await new Promise<void>((done) => server.listen(0, "127.0.0.1", done));
  const { port } = server.address() as AddressInfo;
  return { url: `http://127.0.0.1:${port}`, close: () => server.close() };
}

export function build(root: string, config: Config): string | null {
  if (!config.build) return null;
  const [program, ...args] = config.build;
  const result = spawnSync(program, args, { cwd: root, stdio: "inherit" });
  return result.status === 0 ? null : `The build (${config.build.join(" ")}) exited ${result.status ?? result.signal}`;
}

type Session = { browser: any; site: string; close: () => Promise<void> };

export async function open(root: string, here: string, config: Config, mocksOnly = false): Promise<Session> {
  const { chromium } = load("playwright", root).module;
  const browser = await chromium.launch();
  // The mocks gate serves the package itself at / (its fonts/ holds plan/design/fonts, which the
  // screens link as ../fonts/), then the project for anything else a screen links.
  const server = mocksOnly ? await serve(here, join(here, "mocks"), resolve(root, config.serve))
    : await serve(resolve(root, config.serve), join(here, "mocks"));
  return { browser, site: server.url, close: async () => { server.close(); await browser.close(); } };
}

/** A fresh page at one width and theme. A screen's `clock` (the time its mock shows) fixes the
 * page's Date there, and its `timezone` the zone local time is read in, so time-dependent content
 * renders as approved (P4-G finding 98). */
async function page(session: Session, width: number, theme: string, config: Config, extra: any = {},
                    when: { clock?: string; timezone?: string } = {}) {
  const context = await session.browser.newContext({
    viewport: { width, height: 900 }, colorScheme: theme, deviceScaleFactor: 1,
    ...(when.timezone ? { timezoneId: when.timezone } : {}), ...extra,
  });
  if (when.clock) await context.clock.setFixedTime(new Date(when.clock));
  if (config.dark_class) {
    await context.addInitScript(([name, dark]: [string, boolean]) => {
      document.addEventListener("DOMContentLoaded", () => document.documentElement.classList.toggle(name, dark));
    }, [config.dark_class, theme === "dark"]);
  }
  return { context, page: await context.newPage() };
}

async function visit(target: any, url: string, settle: number) {
  await target.goto(url, { waitUntil: "load" });
  await target.waitForTimeout(settle);
}

function each(config: Config, widths: number[] = config.widths) {
  const runs: { screen: string; path: string; width: number; theme: string; clock?: string; timezone?: string }[] = [];
  for (const [screen, spec] of Object.entries(config.screens)) {
    for (const width of widths) for (const theme of config.themes) {
      runs.push({ screen, path: spec.path, width, theme, clock: spec.clock, timezone: spec.timezone });
    }
  }
  return runs;
}

// --- 3. accessibility ----------------------------------------------------------------------------

const AXE_TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"];

/** axe-core's WCAG 2.x A and AA violations on the open page. */
async function violations(tab: any, axe: string) {
  await tab.addScriptTag({ content: axe });
  return tab.evaluate(async (tags: string[]) => {
    const result = await (window as any).axe.run(document, { runOnly: { type: "tag", values: tags } });
    return result.violations.map((item: any) => ({
      id: item.id, impact: item.impact, help: item.help,
      targets: item.nodes.slice(0, 5).map((node: any) => node.target.join(" ")),
    }));
  }, AXE_TAGS);
}

export async function a11y(session: Session, root: string, config: Config): Promise<string[]> {
  const axe = readFileSync(join(dirname(load("axe-core", root).path), "axe.min.js"), "utf8");
  const problems: string[] = [];
  for (const run of each(config)) {
    const { context, page: tab } = await page(session, run.width, run.theme, config, {}, run);
    await visit(tab, session.site + run.path, config.settle_ms);
    for (const item of await violations(tab, axe)) {
      problems.push(`DESIGN_A11Y ${run.screen} at ${run.width}px ${run.theme}: ${item.id} (${item.impact}): ` +
        `${item.help} - ${item.targets.join(", ")}`);
    }
    await context.close();
  }
  return problems;
}

// --- 4. reduced motion ---------------------------------------------------------------------------

export type Allowance = { properties: string[]; max_ms: number };

/** What motion.json's reduced_motion fallbacks allow: fades (opacity) and colour changes, no
 * longer than the longest duration they name (200 ms when a fade names none). "None" allows
 * nothing, and a negated kind ("no fade", "without colour") allows nothing of that kind. */
export function allowance(motion: any): Allowance {
  const properties = new Set<string>();
  let max = 0;
  for (const entry of Object.values<any>(motion?.interactions ?? {})) {
    const text = String(entry?.reduced_motion ?? "").toLowerCase()
      .replace(/\b(?:no|not|without|never)\s+(?:a\s+|any\s+)?(?:fades?|fading|opacity|dissolves?|colou?rs?)\b/g, " ");
    const kinds: string[] = [];
    if (/fade|opacity|dissolve/.test(text)) kinds.push("opacity");
    if (/colou?r/.test(text)) kinds.push("color", "background-color", "border-color");
    if (!kinds.length) continue;
    kinds.forEach((kind) => properties.add(kind));
    const found = text.match(/(\d+(?:\.\d+)?)\s*(ms|s)\b/);
    max = Math.max(max, found ? parseFloat(found[1]) * (found[2] === "s" ? 1000 : 1) : 200);
  }
  return { properties: [...properties], max_ms: max };
}

// Records every animation the page starts (CSS animations and transitions, and Web Animations
// such as Motion's), checked on each frame from the first one.
const RECORD = `(() => {
  const seen = new WeakSet(), found = [];
  window.__vesperAnimations = found;
  const camel = (name) => name.replace(/[A-Z]/g, (c) => "-" + c.toLowerCase());
  const tick = () => {
    for (const animation of document.getAnimations()) {
      if (seen.has(animation)) continue;
      seen.add(animation);
      const effect = animation.effect, timing = effect ? effect.getComputedTiming() : {};
      const properties = new Set();
      if (animation.transitionProperty) properties.add(animation.transitionProperty);
      for (const frame of effect && effect.getKeyframes ? effect.getKeyframes() : []) {
        for (const key of Object.keys(frame)) {
          if (!["offset", "computedOffset", "easing", "composite"].includes(key)) properties.add(camel(key));
        }
      }
      const target = effect && effect.target;
      found.push({ name: animation.animationName || animation.transitionProperty || animation.id || "animation",
                   target: target ? target.tagName.toLowerCase() + (target.id ? "#" + target.id : "") +
                     (target.classList && target.classList.length ? "." + [...target.classList].slice(0, 3).join(".") : "") : "",
                   duration: Number(timing.duration) || 0, iterations: timing.iterations,
                   properties: [...properties] });
    }
    requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
})();`;

export function motionProblems(found: any[], allowed: Allowance, label: string): string[] {
  const problems: string[] = [];
  for (const item of found) {
    if (item.duration <= 1) continue; // the usual reduced-motion fallback: an instant change
    const finite = item.iterations !== Infinity && item.iterations !== null && Number.isFinite(item.iterations);
    const props = item.properties.filter((name: string) => !allowed.properties.includes(name));
    if (finite && !props.length && item.duration <= allowed.max_ms) continue;
    const why = !finite ? "it repeats forever" : props.length ? `it animates ${props.join(", ")}`
      : `it lasts ${item.duration} ms, over the ${allowed.max_ms} ms the fallbacks allow`;
    problems.push(`DESIGN_MOTION ${label}: ${item.name} on ${item.target || "the page"} runs under ` +
      `prefers-reduced-motion: reduce; ${why} (motion.json allows ` +
      (allowed.properties.length ? `${allowed.properties.join(", ")} up to ${allowed.max_ms} ms)` : "no motion)"));
  }
  return problems;
}

export async function motion(session: Session, config: Config, motionSpec: any): Promise<string[]> {
  const allowed = allowance(motionSpec);
  const problems: string[] = [];
  for (const run of each(config)) {
    const { context, page: tab } = await page(session, run.width, run.theme, config, { reducedMotion: "reduce" },
      run);
    await context.addInitScript({ content: RECORD });
    await visit(tab, session.site + run.path, config.settle_ms);
    // Scroll through the page, so scroll-triggered motion starts too.
    await tab.evaluate(async () => {
      for (let y = 0; y < document.documentElement.scrollHeight; y += window.innerHeight / 2) {
        window.scrollTo(0, y);
        await new Promise((done) => setTimeout(done, 60));
      }
      window.scrollTo(0, 0);
    });
    await tab.waitForTimeout(config.settle_ms);
    const found = await tab.evaluate(() => (window as any).__vesperAnimations);
    problems.push(...motionProblems(found, allowed, `${run.screen} at ${run.width}px ${run.theme}`));
    await context.close();
  }
  return problems;
}

// --- 5. visual fidelity --------------------------------------------------------------------------

// Compares two PNGs in the browser: both drawn at a quarter of their size (which smooths
// anti-aliasing and sub-pixel text differences), then pixelmatch's YIQ colour distance per
// pixel. Area one image has and the other lacks counts as different. Returns the share of
// different pixels, a diff image and the two side by side (mock left, candidate right).
const COMPARE = `async ([mockData, candidateData]) => {
  const image = (data) => new Promise((done, fail) => {
    const img = new Image(); img.onload = () => done(img); img.onerror = fail; img.src = "data:image/png;base64," + data;
  });
  const [mock, candidate] = await Promise.all([image(mockData), image(candidateData)]);
  const LIMIT = 8000, SCALE = 4;
  const width = Math.max(mock.width, candidate.width), height = Math.min(LIMIT, Math.max(mock.height, candidate.height));
  const w = Math.ceil(width / SCALE), h = Math.ceil(height / SCALE);
  const pixels = (img) => {
    const canvas = document.createElement("canvas"); canvas.width = w; canvas.height = h;
    const ctx = canvas.getContext("2d");
    ctx.fillStyle = "rgb(255, 0, 255)"; ctx.fillRect(0, 0, w, h);
    ctx.imageSmoothingEnabled = true; ctx.imageSmoothingQuality = "high";
    ctx.drawImage(img, 0, 0, img.width / SCALE, img.height / SCALE);
    return ctx.getImageData(0, 0, w, h);
  };
  const a = pixels(mock), b = pixels(candidate);
  const yiq = (r, g, bl) => [0.29889531 * r + 0.58662247 * g + 0.11448223 * bl,
    0.59597799 * r - 0.2741761 * g - 0.32180189 * bl, 0.21147017 * r - 0.52261711 * g + 0.31114694 * bl];
  const LIMIT_DELTA = 35215 * 0.1 * 0.1;
  const diff = document.createElement("canvas"); diff.width = w; diff.height = h;
  const dctx = diff.getContext("2d"), out = dctx.createImageData(w, h);
  let different = 0;
  for (let i = 0; i < a.data.length; i += 4) {
    const [y1, i1, q1] = yiq(a.data[i], a.data[i + 1], a.data[i + 2]);
    const [y2, i2, q2] = yiq(b.data[i], b.data[i + 1], b.data[i + 2]);
    const delta = 0.5053 * (y1 - y2) ** 2 + 0.299 * (i1 - i2) ** 2 + 0.1957 * (q1 - q2) ** 2;
    const grey = 255 - 0.1 * (255 - y2);
    if (delta > LIMIT_DELTA) { different++; out.data.set([230, 30, 30, 255], i); }
    else out.data.set([grey, grey, grey, 255], i);
  }
  dctx.putImageData(out, 0, 0);
  const pair = document.createElement("canvas"), gap = 24;
  pair.width = mock.width + gap + candidate.width; pair.height = height;
  const pctx = pair.getContext("2d");
  pctx.fillStyle = "rgb(128, 128, 128)"; pctx.fillRect(0, 0, pair.width, pair.height);
  pctx.drawImage(mock, 0, 0); pctx.drawImage(candidate, mock.width + gap, 0);
  const strip = (canvas) => canvas.toDataURL("image/png").split(",")[1];
  return { share: different / (w * h), diff: strip(diff), pair: strip(pair) };
}`;

export const DEFAULT_THRESHOLD = 0.05;

function save(folder: string | null, name: string, data: Buffer | string) {
  if (!folder) return;
  mkdirSync(folder, { recursive: true });
  writeFileSync(join(folder, name), typeof data === "string" ? Buffer.from(data, "base64") : data);
}

export async function fidelity(session: Session, config: Config, artifacts: string | null): Promise<string[]> {
  const problems: string[] = [];
  const lines: string[] = [];
  for (const run of each(config)) {
    const spec = config.screens[run.screen];
    const threshold = spec.threshold ?? DEFAULT_THRESHOLD;
    const shots: Record<string, Buffer> = {};
    for (const [kind, url] of [["mock", session.site + MOCKS + spec.mock.replace(/^mocks\//, "")],
                               ["candidate", session.site + run.path]]) {
      const { context, page: tab } = await page(session, run.width, run.theme, config, { reducedMotion: "reduce" },
        run);
      await visit(tab, url, config.settle_ms);
      shots[kind] = await tab.screenshot({ fullPage: true, animations: "disabled" });
      await context.close();
    }
    const { context, page: tab } = await page(session, run.width, run.theme, config);
    const result = await tab.evaluate(`(${COMPARE})(${JSON.stringify([shots.mock.toString("base64"),
      shots.candidate.toString("base64")])})`);
    await context.close();
    const stem = `${run.screen}-${run.width}-${run.theme}`;
    // The pair holds both screenshots, so they are not saved again: artifacts count toward the
    // review copy's size limit.
    save(artifacts, `${stem}-side-by-side.png`, result.pair);
    save(artifacts, `${stem}-diff.png`, result.diff);
    const share = (result.share * 100).toFixed(1);
    lines.push(`${stem}: ${share}% different (threshold ${(threshold * 100).toFixed(1)}%)`);
    if (result.share > threshold) {
      problems.push(`DESIGN_FIDELITY ${run.screen} at ${run.width}px ${run.theme}: ${share}% of the page differs ` +
        `from the approved mock, over its ${(threshold * 100).toFixed(1)}% threshold (see ${stem}-side-by-side.png ` +
        `and ${stem}-diff.png)`);
    }
  }
  if (artifacts) save(artifacts, "fidelity.txt", Buffer.from(lines.join("\n") + "\n"));
  return problems;
}

// --- 6. components first: the stories (P4-T4) ---------------------------------------------------

const word = (text: string) => text.toLowerCase().replace(/[^a-z0-9]/g, "");

/** Every component in components.json has a story whose title ends in its name, and every state
 * but "default" is named by one of its stories. */
export function coverage(entries: any[], components: any): string[] {
  const problems: string[] = [];
  for (const [name, spec] of Object.entries<any>(components?.components ?? {})) {
    const own = entries.filter((entry) => word(String(entry.title).split("/").pop() ?? "") === word(name));
    if (!own.length) {
      problems.push(`DESIGN_STORIES ${name}: no story (components.json lists it; give it a story whose title ends in ${name})`);
      continue;
    }
    for (const state of Array.isArray(spec?.states) ? spec.states : []) {
      if (word(String(state)) === "default") continue;
      if (!own.some((entry) => word(String(entry.name)).includes(word(String(state))))) {
        problems.push(`DESIGN_STORIES ${name}: no story shows state ${state} (name a story after it)`);
      }
    }
  }
  return problems;
}

/** Build Storybook statically, check every component and state has a story, open each story at
 * each width and theme, fail on a story that does not render or has an axe-core violation, and
 * save its screenshot (<story>-<width>-<theme>-story.png) and stories.txt for the designer. */
export async function stories(root: string, here: string, config: Config, components: any,
                              artifacts: string | null): Promise<string[]> {
  const book = config.storybook;
  if (!book) throw new Error("config.json names no storybook (see gates/design/README.md)");
  if (book.build) {
    const [program, ...args] = book.build;
    const result = spawnSync(program, args, { cwd: root, stdio: "inherit" });
    if (result.status !== 0) throw new Error(`The Storybook build (${book.build.join(" ")}) exited ${result.status ?? result.signal}`);
  }
  const out = resolve(root, book.out);
  let index: any;
  try {
    index = JSON.parse(readFileSync(join(out, "index.json"), "utf8"));
  } catch {
    throw new Error(`${book.out}/index.json is missing or unreadable: build Storybook 7 or later statically ` +
      "(storybook build) into storybook.out");
  }
  const entries = Object.values<any>(index?.entries ?? {}).filter((entry) => entry?.type === "story"
    && typeof entry.id === "string" && typeof entry.title === "string" && typeof entry.name === "string");
  if (!entries.length) return ["DESIGN_STORIES the Storybook build has no stories"];
  const problems = coverage(entries, components);
  save(artifacts, "stories.txt", Buffer.from(entries.map((entry) => `${entry.title}: ${entry.name} (${entry.id})`)
    .join("\n") + "\n"));
  const axe = readFileSync(join(dirname(load("axe-core", root).path), "axe.min.js"), "utf8");
  const { chromium } = load("playwright", root).module;
  const browser = await chromium.launch();
  const server = await serve(out, join(here, "mocks"));
  const session: Session = { browser, site: server.url, close: async () => { server.close(); await browser.close(); } };
  try {
    for (const entry of entries) for (const width of config.widths) for (const theme of config.themes) {
      const label = `${entry.id} at ${width}px ${theme}`;
      const { context, page: tab } = await page(session, width, theme, config);
      await visit(tab, `${session.site}/iframe.html?id=${encodeURIComponent(entry.id)}&viewMode=story`, config.settle_ms);
      if (await tab.evaluate(() => document.body.classList.contains("sb-show-errordisplay"))) {
        problems.push(`DESIGN_STORIES ${label}: the story failed to render`);
        await context.close();
        continue;
      }
      save(artifacts, `${entry.id.replace(/[^A-Za-z0-9_-]/g, "_")}-${width}-${theme}-story.png`,
        await tab.screenshot({ fullPage: true, animations: "disabled" }));
      for (const item of await violations(tab, axe)) {
        problems.push(`DESIGN_STORIES ${label}: ${item.id} (${item.impact}): ${item.help} - ${item.targets.join(", ")}`);
      }
      await context.close();
    }
  } finally {
    await session.close();
  }
  return problems;
}

// --- 2. anti-pattern lint: dom rules -------------------------------------------------------------

// One function per dom rule in anti-patterns.md, each returning what it found on the page. They
// run in the page and share the helpers in DOM_HELPERS.
const DOM_HELPERS = `
const visible = (el) => { const box = el.getBoundingClientRect(), style = getComputedStyle(el);
  return box.width > 0 && box.height > 0 && style.visibility !== "hidden" && style.display !== "none" && Number(style.opacity) > 0; };
const name = (el) => el.tagName.toLowerCase() + (el.id ? "#" + el.id : "") + (el.classList.length ? "." + [...el.classList].slice(0, 2).join(".") : "");
const canvas = document.createElement("canvas"); canvas.width = canvas.height = 1;
const ctx = canvas.getContext("2d", { willReadFrequently: true });
const rgba = (color) => { ctx.clearRect(0, 0, 1, 1); ctx.fillStyle = "rgba(0, 0, 0, 0)"; ctx.fillStyle = color; ctx.fillRect(0, 0, 1, 1);
  const d = ctx.getImageData(0, 0, 1, 1).data; return [d[0], d[1], d[2], d[3] / 255]; };
const oklch = ([r, g, b]) => { const lin = (c) => { c /= 255; return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; };
  const [R, G, B] = [lin(r), lin(g), lin(b)];
  const l = Math.cbrt(0.4122214708 * R + 0.5363325363 * G + 0.0514459929 * B);
  const m = Math.cbrt(0.2119034982 * R + 0.6806995451 * G + 0.1073969566 * B);
  const s = Math.cbrt(0.0883024619 * R + 0.2817188376 * G + 0.6299787005 * B);
  const L = 0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s;
  const A = 1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s;
  const Bb = 0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s;
  return [L, Math.hypot(A, Bb)]; };
const painted = (el) => { for (let at = el; at; at = at.parentElement) { const c = rgba(getComputedStyle(at).backgroundColor);
  if (c[3] > 0) return { el: at, color: c }; } return { el: null, color: [255, 255, 255, 1] }; };
`;

export const DOM_RULES: Record<string, string> = {
  // AP-02: a centred hero followed by three identical cards.
  "AP-02": `() => {
    const h1 = [...document.querySelectorAll("h1")].find(visible);
    if (!h1) return [];
    const centred = (el) => el && getComputedStyle(el).textAlign === "center";
    if (!(centred(h1) || centred(h1.parentElement))) return [];
    const header = document.querySelector("header, [role=banner]");
    let section = h1;
    while (section.parentElement && section.parentElement !== document.body && section.parentElement.tagName !== "MAIN"
           && !(header && section.parentElement.contains(header))) section = section.parentElement;
    const places = [section, section.nextElementSibling].filter(Boolean);
    const found = [];
    for (const place of places) for (const row of [place, ...place.querySelectorAll("*")]) {
      const items = [...row.children].filter(visible);
      if (items.length !== 3 || items.length !== row.children.length) continue;
      const boxes = items.map((el) => el.getBoundingClientRect());
      const tags = items.map((el) => [...el.children].map((child) => child.tagName).join(","));
      const same = boxes.every((box) => Math.abs(box.width - boxes[0].width) <= 2 && Math.abs(box.top - boxes[0].top) <= 2)
        && tags.every((tag) => tag === tags[0]);
      const full = items.every((el) => el.querySelector("h2, h3, h4, h5, h6, [role=heading]") && el.querySelector("p"));
      if (same && full) { found.push("a centred h1 then three identical cards in " + name(row)); return found; }
    }
    return found;
  }`,
  // AP-05: a card-like element inside another. A control is not a card however it is drawn, and
  // nor is anything inside a label, button or other control (a radio tile's indicator disc); what
  // sits inside a link is still checked (P4-G finding 97).
  "AP-05": `() => {
    const HOLDERS = "button, input, select, textarea, summary, label, [role=button], [role=radio], " +
      "[role=checkbox], [role=switch], [role=tab], [role=option], [role=menuitem]";
    const CONTROLS = HOLDERS + ", a[href], [role=link]";
    const cardLike = (el) => { if (el.matches(CONTROLS) || el.closest(HOLDERS)) return false; const style = getComputedStyle(el);
      const border = ["Top", "Right", "Bottom", "Left"].some((side) => parseFloat(style["border" + side + "Width"]) > 0
        && style["border" + side + "Style"] !== "none" && rgba(style["border" + side + "Color"])[3] > 0);
      if (!(border || style.boxShadow !== "none") || !(parseFloat(style.borderTopLeftRadius) > 0)) return false;
      const own = rgba(style.backgroundColor); if (own[3] === 0) return false;
      const parent = el.parentElement ? painted(el.parentElement).color : [255, 255, 255, 1];
      return own.slice(0, 3).some((value, index) => value !== parent[index]); };
    const cards = [...document.body.querySelectorAll("*")].filter((el) => visible(el) && cardLike(el));
    const found = [];
    for (const card of cards) { const inner = cards.find((other) => other !== card && card.contains(other));
      if (inner) found.push(name(inner) + " inside " + name(card)); if (found.length >= 5) break; }
    return found;
  }`,
  // AP-06: grey text on a coloured background.
  "AP-06": `() => {
    const found = [];
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    const seen = new Set();
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      const el = node.parentElement;
      if (!el || seen.has(el) || !node.textContent.trim() || !visible(el)) continue;
      seen.add(el);
      const [L, C] = oklch(rgba(getComputedStyle(el).color));
      const bg = painted(el); const [, bC] = oklch(bg.color);
      if (C < 0.03 && L >= 0.35 && L <= 0.8 && bC > 0.08) found.push(name(el) + " on " + name(bg.el));
      if (found.length >= 5) break;
    }
    return found;
  }`,
  // AP-07: a default font as the display face.
  "AP-07": `() => {
    const DEFAULTS = ["inter", "roboto", "arial", "helvetica", "helvetica neue", "system-ui", "-apple-system",
      "blinkmacsystemfont", "segoe ui", "sans-serif", "serif"];
    const loaded = new Set([...document.fonts].filter((face) => face.status === "loaded")
      .map((face) => face.family.replace(/^["']|["']$/g, "").toLowerCase()));
    const found = [];
    for (const el of document.querySelectorAll("h1, h2")) {
      if (!visible(el)) continue;
      const first = getComputedStyle(el).fontFamily.split(",")[0].trim().replace(/^["']|["']$/g, "").toLowerCase();
      if (DEFAULTS.includes(first)) found.push(name(el) + " uses " + first);
      else if (!loaded.has(first)) found.push(name(el) + " names " + first + ", which is not a loaded font face");
    }
    return found;
  }`,
};

export async function domRules(session: Session, config: Config, rules: Rule[]): Promise<string[]> {
  const problems: string[] = [];
  for (const rule of rules) {
    const body = DOM_RULES[rule.id];
    if (!body) {
      problems.push(`${rule.id}: anti-patterns.md has a dom rule this gate cannot run; update gates/design`);
      continue;
    }
    for (const run of each(config, rule.widths ?? config.widths)) {
      const { context, page: tab } = await page(session, run.width, run.theme, config, {}, run);
      await visit(tab, session.site + run.path, config.settle_ms);
      await tab.evaluate(() => document.fonts.ready);
      const found: string[] = await tab.evaluate(`(() => { ${DOM_HELPERS}; return (${body})(); })()`);
      for (const item of found) {
        problems.push(`${rule.id} ${rule.title}: ${run.screen} at ${run.width}px ${run.theme}: ${item}`);
      }
      await context.close();
    }
  }
  return problems;
}
