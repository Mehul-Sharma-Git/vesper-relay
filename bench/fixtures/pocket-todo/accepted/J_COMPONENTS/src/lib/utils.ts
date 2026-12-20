import { type ClassValue, clsx } from "clsx";
import { extendTailwindMerge } from "tailwind-merge";

// The theme's own scales (tokens.json through scripts/theme.mjs). tailwind-merge must know them,
// or it reads `text-body` as a colour and drops it next to `text-foreground`.
const twMerge = extendTailwindMerge({
  extend: {
    theme: {
      text: [
        "display",
        "display-phone",
        "index",
        "title",
        "todo",
        "body",
        "meta",
        "label",
        "count",
        "eyebrow",
      ],
      spacing: ["2xs", "xs", "sm", "md", "lg", "xl", "2xl", "3xl", "target", "panel", "measure", "dialog"],
      shadow: ["dialog"],
      font: ["display", "sans"],
    },
  },
});

/** Joins class names and lets a later Tailwind class win over an earlier one (shadcn/ui). */
export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}
