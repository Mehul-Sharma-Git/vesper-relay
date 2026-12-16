// Adapted from shadcn/ui's Button (https://ui.shadcn.com, MIT licence, (c) 2023 shadcn).
// Re-themed for Crumb & Co. (components.json Button): every colour, size, radius, duration and
// easing comes from the generated theme (tokens.json). No disabled style: no action on the page is
// ever unavailable.
import { cva } from "class-variance-authority";

export const buttonVariants = cva(
  "inline-flex items-center justify-center gap-xs rounded-full border-2 font-body text-body font-bold no-underline transition-[background-color,border-color] duration-fast ease-standard",
  {
    variants: {
      variant: {
        primary:
          "border-primary bg-primary text-primary-foreground hov:border-primary-hover hov:bg-primary-hover",
        outline: "border-rule bg-transparent text-foreground hov:bg-sunk",
      },
      size: {
        default: "min-h-control-lg px-lg",
      },
    },
    defaultVariants: { variant: "primary", size: "default" },
  },
);
