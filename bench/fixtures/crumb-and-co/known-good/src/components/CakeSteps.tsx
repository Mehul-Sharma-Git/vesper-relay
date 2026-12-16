// components.json CakeSteps: how to order a celebration cake, in three steps.
import { cn } from "@/lib/utils";

const STEPS = [
  { title: "Choose a size and flavour", detail: "Sizes and starting prices are below." },
  { title: "Tell us the date and message", detail: "By email or phone, at least 10 days ahead." },
  { title: "Confirm and pay a deposit", detail: "In the shop or by phone, and the cake goes in the book." },
];

export function CakeSteps({ className }: { className?: string }) {
  return (
    <ol data-region="cake-steps" className={cn("m-0 mb-xl list-none p-0", className)}>
      {STEPS.map((step, index) => (
        <li
          key={step.title}
          className="relative min-h-[calc(var(--spacing-numeral)+var(--spacing-md))] pb-md pl-[calc(var(--spacing-numeral)+var(--spacing-md))] not-last:after:absolute not-last:after:top-[calc(var(--spacing-numeral)+var(--spacing-2xs))] not-last:after:bottom-2xs not-last:after:left-[calc(var(--spacing-numeral)/2)] not-last:after:-translate-x-1/2 not-last:after:border-l-2 not-last:after:border-dashed not-last:after:border-control not-last:after:content-['']"
        >
          <span
            aria-hidden="true"
            className="absolute top-0 left-0 grid size-numeral place-items-center rounded-full bg-primary font-display text-label font-bold text-primary-foreground"
          >
            {index + 1}
          </span>
          <b className="block">
            <span className="sr-only">Step {index + 1}: </span>
            {step.title}
          </b>
          <span className="text-muted-foreground">{step.detail}</span>
        </li>
      ))}
    </ol>
  );
}
