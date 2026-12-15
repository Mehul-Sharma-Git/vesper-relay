// Source scans for the design gates (P4-T3): token compliance and the anti-pattern lint's
// `source` and `share` rules. Plain Node, no browser.
import { readdirSync, readFileSync, statSync } from "node:fs";
import { extname, join, relative, sep } from "node:path";

export type Config = {
  source: string[];
  token_files: string[];
  build: string[] | null;
  serve: string;
  dark_class: string | null;
  widths: number[];
  themes: string[];
  settle_ms: number;
  screens: Record<string, { path: string; mock: string; threshold?: number; clock?: string; timezone?: string }>;
  storybook?: { build: string[] | null; out: string } | null;
};

export type Rule = {
  id: string;
  title: string;
  check: "source" | "share" | "dom";
  files?: string[];
  pattern?: string;
  among?: string;
  ignore_case?: boolean;
  max_share?: number;
  min_count?: number;
  widths?: number[];
  test?: string;
  fails?: string[];
  passes?: string[];
};

// Folders no scan enters: tools, build caches and Vesper's own copies.
const SKIP_DIRS = new Set(["node_modules", ".git", ".vesper-design", ".vesper-gates", ".builder", ".pnpm-store"]);
// Tests, fixtures and stories are not shipped interface (anti-patterns.md, "How the rules work").
const TEST_DIRS = new Set(["test", "tests", "__tests__", "fixtures", "__fixtures__", "e2e", "__mocks__"]);
const TEST_FILE = /\.(?:test|spec|stories)\.[A-Za-z0-9]+$/;
export const STYLE_EXTENSIONS = ["css", "scss", "sass", "less", "ts", "tsx", "js", "jsx", "mjs", "html", "astro",
  "vue", "svelte", "mdx"];

export function isTest(path: string): boolean {
  const parts = path.split(/[\\/]/);
  return parts.slice(0, -1).some((part) => TEST_DIRS.has(part)) || TEST_FILE.test(parts[parts.length - 1]);
}

/** Every file under the configured source entries, as paths relative to root (forward slashes). */
export function sourceFiles(root: string, entries: string[]): string[] {
  const found = new Set<string>();
  const walk = (path: string) => {
    let info;
    try {
      info = statSync(path);
    } catch {
      return;
    }
    if (info.isDirectory()) {
      for (const name of readdirSync(path).sort()) {
        if (!SKIP_DIRS.has(name)) walk(join(path, name));
      }
    } else if (info.isFile()) {
      found.add(relative(root, path).split(sep).join("/"));
    }
  };
  for (const entry of entries) walk(join(root, entry));
  return [...found].sort();
}

/** Comments blanked out (newlines kept, so line numbers stay right). */
export function stripComments(text: string): string {
  const blank = (match: string) => match.replace(/[^\n]/g, " ");
  return text.replace(/\/\*[\s\S]*?\*\//g, blank).replace(/<!--[\s\S]*?-->/g, blank);
}

function lineOf(text: string, index: number): number {
  let line = 1;
  for (let at = text.indexOf("\n"); at !== -1 && at < index; at = text.indexOf("\n", at + 1)) line++;
  return line;
}

// --- 1. token compliance -----------------------------------------------------------------------

// Raw colours: hex, and the colour functions. A hex after "&" is an HTML entity, after a word
// character it is part of a name; "#" inside a word is not a colour.
const HEX = /(^|[^\w&#-])(#(?:[0-9a-f]{8}|[0-9a-f]{6}|[0-9a-f]{3,4}))(?![\w-])/gi;
const COLOR_FUNCTION = /(?<![\w$.-])((?:rgba?|hsla?|hwb|lab|lch|oklab|oklch|color)\()/gi;
// Raw pixel sizes, including Tailwind arbitrary values such as w-[13px]; 0px is not a size.
const PX = /(?<![\w$.#-])(-?(?:\d+(?:\.\d+)?|\.\d+)px)\b/g;

// A "#name" that is a link target or a fragment reference, not a colour: href="#add", to='#cafe',
// id="#fade" (sic), xlink:href, and url(#feed) in SVG.
const FRAGMENT = /(?:(?:href|to|id)\s*=\s*\{?\s*["'`]|url\(\s*["']?)$/i;

export function rawValues(text: string): { index: number; value: string }[] {
  const found: { index: number; value: string }[] = [];
  for (const match of text.matchAll(HEX)) {
    const index = match.index + match[1].length;
    if (FRAGMENT.test(text.slice(Math.max(0, index - 24), index))) continue;
    found.push({ index, value: match[2] });
  }
  for (const match of text.matchAll(COLOR_FUNCTION)) found.push({ index: match.index, value: match[1] });
  for (const match of text.matchAll(PX)) {
    if (parseFloat(match[1]) !== 0) found.push({ index: match.index, value: match[1] });
  }
  return found.sort((a, b) => a.index - b.index);
}

export function tokens(root: string, config: Config): string[] {
  const allowed = new Set(config.token_files);
  const problems: string[] = [];
  for (const path of sourceFiles(root, config.source)) {
    if (allowed.has(path) || isTest(path) || !STYLE_EXTENSIONS.includes(extname(path).slice(1).toLowerCase())) continue;
    const text = stripComments(readFileSync(join(root, path), "utf8"));
    for (const item of rawValues(text)) {
      problems.push(`DESIGN_TOKENS ${path}:${lineOf(text, item.index)}: raw value ${item.value} ` +
        "(use a design token; only the generated token/theme files may hold raw values)");
    }
  }
  return problems;
}

// --- 2. anti-pattern lint: source and share rules ----------------------------------------------

export function regex(source: string, ignoreCase?: boolean): RegExp {
  return new RegExp(source, "gu" + (ignoreCase ? "i" : ""));
}

function count(pattern: RegExp, text: string): number {
  return [...text.matchAll(pattern)].length;
}

/** A rule's own fails/passes examples must behave, or the rule cannot be trusted (P4-T1). A
 * source rule judges each example; a share rule judges each list as one set of files. */
export function selfTest(rule: Rule): string | null {
  if (rule.check === "dom") return null;
  const misses = `${rule.id}'s rule misses its own failing example`;
  const catches = `${rule.id}'s rule catches its own passing example`;
  if (rule.check === "share") {
    if (!shareFails(rule, rule.fails ?? []).failed) return misses;
    return shareFails(rule, rule.passes ?? []).failed ? catches : null;
  }
  const hit = (text: string) => count(regex(rule.pattern!, rule.ignore_case), text) > 0;
  if ((rule.fails ?? []).some((text) => !hit(text))) return misses;
  return (rule.passes ?? []).some(hit) ? catches : null;
}

function shareFails(rule: Rule, texts: string[]): { failed: boolean; hits: number; among: number } {
  const pattern = regex(rule.pattern!, rule.ignore_case);
  const among = regex(rule.among!, rule.ignore_case);
  let hits = 0, total = 0;
  for (const text of texts) {
    hits += count(pattern, text);
    total += count(among, text);
  }
  return { failed: hits >= (rule.min_count ?? 1) && total > 0 && hits / total > rule.max_share!, hits, among: total };
}

export function sourceRules(root: string, config: Config, rules: Rule[]): string[] {
  const problems: string[] = [];
  const files = sourceFiles(root, config.source).filter((path) => !isTest(path));
  const text = new Map(files.map((path) => [path, readFileSync(join(root, path), "utf8")]));
  const matching = (rule: Rule) => files.filter((path) => (rule.files ?? []).includes(extname(path).slice(1).toLowerCase()));
  for (const rule of rules) {
    if (rule.check === "source") {
      const pattern = regex(rule.pattern!, rule.ignore_case);
      for (const path of matching(rule)) {
        const body = text.get(path)!;
        for (const match of body.matchAll(pattern)) {
          problems.push(`${rule.id} ${rule.title}: ${path}:${lineOf(body, match.index)}: ${JSON.stringify(match[0].trim())}`);
        }
      }
    } else if (rule.check === "share") {
      const paths = matching(rule);
      const result = shareFails(rule, paths.map((path) => text.get(path)!));
      if (result.failed) {
        problems.push(`${rule.id} ${rule.title}: ${result.hits} of ${result.among} matches across ` +
          `${paths.length} files (more than ${Math.round(rule.max_share! * 100)}%)`);
      }
    }
  }
  return problems;
}
