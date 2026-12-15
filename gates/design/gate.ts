// Vesper's design gates (P4-T3). QA's overlay copies this folder into the candidate's gate copy
// as .vesper-design/, and each gate runs as a command gate:
//
//   node .vesper-design/gate.ts tokens|antipatterns|a11y|motion|fidelity|stories|mocks
//
// from the candidate's root (`mocks` runs the dom rules on the approved screens themselves, before
// approval, so a screen the gates would fail is caught while it can still change). config.json (beside this file) says what to scan, build, serve and
// screenshot; rules.json holds anti-patterns.md's rules; mocks/ the approved screens; motion.json
// the approved motion spec; components.json the approved component inventory (P4-T4). Exit 0 passes, 1 fails, 2 means the gate could not run.
import { readFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { a11y, build, domRules, fidelity, MOCKS, motion, open, stories } from "./browser.ts";
import { type Config, type Rule, selfTest, sourceRules, tokens } from "./source.ts";

const GATES = ["tokens", "antipatterns", "a11y", "motion", "fidelity", "stories", "mocks"];
// A screen's clock: the instant its mock shows, as an ISO 8601 date and time with its UTC offset.
const CLOCK = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d{1,3})?)?(Z|[+-]\d{2}:\d{2})$/;
const DEFAULTS: Config = {
  source: ["src"], token_files: [], build: null, serve: ".", dark_class: null, widths: [375, 1280],
  themes: ["light", "dark"], settle_ms: 300, screens: {}, storybook: null,
};

function json(path: string): any {
  return JSON.parse(readFileSync(path, "utf8"));
}

export function config(here: string): Config {
  const data = { ...DEFAULTS, ...json(join(here, "config.json")) };
  const list = (value: unknown) => Array.isArray(value) && value.every((item) => typeof item === "string");
  if (!list(data.source) || !list(data.token_files) || typeof data.serve !== "string"
      || !(data.build === null || (list(data.build) && data.build.length))
      || !(data.dark_class === null || typeof data.dark_class === "string")
      || !Array.isArray(data.widths) || !data.widths.length || !data.widths.every((w: unknown) => Number.isInteger(w))
      || !Array.isArray(data.themes) || !data.themes.length || !data.themes.every((t: string) => ["light", "dark"].includes(t))
      || typeof data.screens !== "object" || data.screens === null
      || !(data.storybook === null || (typeof data.storybook === "object" && typeof data.storybook.out === "string"
        && (data.storybook.build === null || (list(data.storybook.build) && data.storybook.build.length))))) {
    throw new Error("config.json: see gates/design/README.md for its fields");
  }
  for (const [name, screen] of Object.entries<any>(data.screens)) {
    if (typeof screen?.path !== "string" || !screen.path.startsWith("/") || typeof screen.mock !== "string"
        || !(screen.threshold === undefined || (typeof screen.threshold === "number" && screen.threshold >= 0
          && screen.threshold <= 1))) {
      throw new Error(`config.json: screen ${name} needs a path starting with /, a mock and an optional threshold (0 to 1)`);
    }
    if (screen.clock !== undefined && !(typeof screen.clock === "string" && CLOCK.test(screen.clock)
        && !Number.isNaN(Date.parse(screen.clock)))) {
      throw new Error(`config.json: screen ${name}'s clock must be the time its mock shows, with its UTC offset ` +
        `(for example 2026-06-11T10:40:00+01:00)`);
    }
    if (screen.timezone !== undefined && !(typeof screen.timezone === "string" && knownZone(screen.timezone))) {
      throw new Error(`config.json: screen ${name}'s timezone must be an IANA time zone such as Europe/London`);
    }
  }
  return data;
}

function knownZone(zone: string): boolean {
  if (!/^[A-Za-z][A-Za-z0-9_+\-]*(\/[A-Za-z0-9_+\-]+)*$/.test(zone)) return false;
  try {
    new Intl.DateTimeFormat("en", { timeZone: zone });
    return true;
  } catch {
    return false;
  }
}

/** The config with each screen pointed at its own approved mock (labelled "<screen> mock"). */
function mockScreens(settings: Config): Config {
  const screens: Config["screens"] = {};
  for (const [name, spec] of Object.entries(settings.screens)) {
    screens[`${name} mock`] = { ...spec, path: MOCKS + spec.mock.replace(/^mocks\//, "") };
  }
  return { ...settings, screens };
}

async function main(gate: string): Promise<number> {
  const here = dirname(fileURLToPath(import.meta.url));
  const root = process.cwd();
  const settings = config(here);
  const rules: Rule[] = json(join(here, "rules.json")).rules;
  if (gate !== "tokens" && gate !== "stories" && !Object.keys(settings.screens).length) {
    throw new Error("config.json names no screens to check");
  }
  let problems: string[] = [];
  if (gate === "tokens") {
    problems = tokens(root, settings);
  } else if (gate === "stories") {
    problems = await stories(root, here, settings, json(join(here, "components.json")),
      process.env.VESPER_ARTIFACTS ? resolve(process.env.VESPER_ARTIFACTS) : null);
  } else {
    if (gate === "antipatterns" || gate === "mocks") {
      const broken = rules.map(selfTest).filter(Boolean) as string[];
      if (broken.length) throw new Error(broken.join("\n"));
    }
    if (gate === "antipatterns") problems = sourceRules(root, settings, rules);
    if (gate !== "mocks") {
      const failed = build(root, settings);
      if (failed) throw new Error(failed);
    }
    const session = await open(root, here, settings, gate === "mocks");
    try {
      if (gate === "antipatterns") problems.push(...await domRules(session, settings, rules.filter((r) => r.check === "dom")));
      if (gate === "mocks") problems = await domRules(session, mockScreens(settings), rules.filter((r) => r.check === "dom"));
      if (gate === "a11y") problems = await a11y(session, root, settings);
      if (gate === "motion") problems = await motion(session, settings, json(join(here, "motion.json")));
      if (gate === "fidelity") problems = await fidelity(session, settings, process.env.VESPER_ARTIFACTS
        ? resolve(process.env.VESPER_ARTIFACTS) : null);
    } finally {
      await session.close();
    }
  }
  for (const line of problems) console.log("FAIL " + line);
  console.log(problems.length ? `design gate ${gate}: ${problems.length} problem(s)` : `design gate ${gate}: passed`);
  return problems.length ? 1 : 0;
}

const gate = process.argv[2];
if (!GATES.includes(gate)) {
  console.error(`usage: node gate.ts ${GATES.join("|")}`);
  process.exit(2);
}
main(gate).then((code) => process.exit(code), (error) => {
  console.error(`design gate ${gate} could not run: ${error instanceof Error ? error.message : error}`);
  process.exit(2);
});
