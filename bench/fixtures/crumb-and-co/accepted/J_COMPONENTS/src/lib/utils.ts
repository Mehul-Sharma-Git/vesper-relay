import { type ClassValue, clsx } from "clsx";
import { extendTailwindMerge } from "tailwind-merge";

// tailwind-merge must know the theme's own scales (tokens.json), or it reads a size such as
// `text-body` as a colour and drops it next to `text-foreground`.
const twMerge = extendTailwindMerge({
  extend: {
    theme: {
      text: [
        "display-sm",
        "display-md",
        "display-lg",
        "heading-sm",
        "heading-lg",
        "title-lg",
        "title",
        "label",
        "lead",
        "body",
        "small",
        "caption",
        "tag",
        "wordmark",
      ],
      spacing: [
        "2xs",
        "xs",
        "sm",
        "md",
        "lg",
        "xl",
        "2xl",
        "3xl",
        "gutter",
        "gutter-wide",
        "control",
        "control-lg",
        "rail",
        "main",
        "measure",
        "numeral",
        "dot",
        "disc-6",
        "disc-8",
        "disc-10",
      ],
    },
  },
});

/** Joins class names and lets a later Tailwind class win over an earlier one (shadcn/ui). */
export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}
