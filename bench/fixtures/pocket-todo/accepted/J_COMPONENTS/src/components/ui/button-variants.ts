// Adapted from shadcn/ui's Button (https://ui.shadcn.com, MIT licence, (c) 2023 shadcn).
// Re-themed for Pocket Todo's Notebook direction (plan/design/components.json, Button): every
// colour, size, radius, duration and easing comes from the generated theme (tokens.json). Hover
// and press change colour or underline only, never size or position (AP-18).
import { cva } from "class-variance-authority";

export const buttonVariants = cva(
  [
    "inline-flex min-h-target min-w-target cursor-pointer items-center justify-center gap-xs whitespace-nowrap",
    "transition-[color,background-color,border-color,text-decoration-color] duration-fast ease-move",
    "focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-ring",
    "aria-disabled:cursor-default",
  ],
  {
    variants: {
      variant: {
        primary:
          "rounded-md bg-primary text-body font-semibold text-primary-foreground hover:bg-primary/90 active:bg-primary/80",
        secondary:
          "rounded-md border border-input bg-secondary text-body font-medium text-secondary-foreground hover:bg-muted active:bg-muted",
        destructive:
          "rounded-md bg-destructive text-body font-semibold text-destructive-foreground hover:bg-destructive/90 active:bg-destructive/80",
        quiet:
          "text-meta font-normal text-foreground underline decoration-input underline-offset-4 hover:decoration-current active:decoration-current",
        "quiet-danger":
          "text-meta font-normal text-destructive underline decoration-input underline-offset-4 hover:decoration-current active:decoration-current",
        filter: [
          "-mb-px border-b-3 border-transparent text-meta font-normal text-muted-foreground",
          "hover:text-foreground active:text-foreground",
          "aria-pressed:border-primary aria-pressed:font-semibold aria-pressed:text-foreground",
        ],
        "row-delete":
          "-mr-xs text-count font-normal text-muted-foreground hover:text-foreground hover:underline active:text-foreground",
      },
      size: {
        default: "",
        text: "",
      },
    },
    compoundVariants: [
      { size: "default", variant: ["primary", "destructive"], className: "px-lg" },
      {
        size: "default",
        variant: ["secondary", "quiet", "quiet-danger", "filter", "row-delete"],
        className: "px-md",
      },
      {
        size: "text",
        variant: ["primary", "destructive", "secondary", "quiet", "quiet-danger"],
        className: "px-sm",
      },
      { size: "text", variant: "filter", className: "px-2xs" },
      { size: "text", variant: "row-delete", className: "px-xs" },
    ],
    defaultVariants: { variant: "primary", size: "default" },
  },
);

export type ButtonVariant =
  "primary" | "secondary" | "destructive" | "quiet" | "quiet-danger" | "filter" | "row-delete";

/** The size each variant takes when none is given: filled buttons `default`, text buttons `text`. */
export function defaultSize(variant: ButtonVariant): "default" | "text" {
  return variant === "primary" || variant === "destructive" || variant === "secondary" ? "default" : "text";
}
