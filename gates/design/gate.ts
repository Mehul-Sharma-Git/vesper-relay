// Vesper's design gates (P4-T3). QA's overlay copies this folder into the candidate's gate copy
// as .vesper-design/, and each gate runs as a command gate:
//
//   node .vesper-design/gate.ts tokens|antipatterns|a11y|motion|fidelity|stories
//
// from the candidate's root. config.json (beside this file) says what to scan, build, serve and
// screenshot; rules.json holds anti-patterns.md's rules; mocks/ the approved screens; motion.json
// the approved motion spec; components.json the approved component inventory (P4-T4). Exit 0 passes, 1 fails, 2 means the gate could not run.
import { readFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { a11y, build, domRules, fidelity, motion, open, stories } from "./browser.ts";
import { type Config, type Rule, selfTest, sourceRules, tokens } from "./source.ts";

const GATES = ["tokens", "antipatterns", "a11y", "motion", "fidelity", "stories"];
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
  }
  return data;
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
    if (gate === "antipatterns") {
      const broken = rules.map(selfTest).filter(Boolean) as string[];
      if (broken.length) throw new Error(broken.join("\n"));
      problems = sourceRules(root, settings, rules);
    }
    const failed = build(root, settings);
    if (failed) throw new Error(failed);
    const session = await open(root, here, settings);
    try {
      if (gate === "antipatterns") problems.push(...await domRules(session, settings, rules.filter((r) => r.check === "dom")));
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
