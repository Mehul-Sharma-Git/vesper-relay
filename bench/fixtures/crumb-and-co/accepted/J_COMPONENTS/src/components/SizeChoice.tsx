// components.json SizeChoice: one cake-size tile over a visually hidden native radio, so it checks
// before hydration and with JavaScript off. The disc is drawn to scale (spacing.disc-6/-8/-10).
import type { CakeSize } from "@/lib/bakery-types";
import { cn } from "@/lib/utils";

export interface SizeChoiceProps extends CakeSize {
  checked: boolean;
  onChange: (value: string) => void;
  /** The radio group's name. */
  name?: string;
  className?: string;
}

const DISC: Record<string, string> = { "6": "size-disc-6", "8": "size-disc-8", "10": "size-disc-10" };

export function SizeChoice({
  value,
  label,
  price,
  serves,
  checked,
  onChange,
  name = "size",
  className,
}: SizeChoiceProps) {
  return (
    <label
      className={cn(
        "group relative flex cursor-pointer flex-col items-center gap-2xs rounded-md border-2 border-control bg-surface px-2xs py-sm text-center transition-[background-color,border-color] duration-fast ease-enter hov:border-rule has-[input:checked]:border-rule has-[input:checked]:bg-selected has-[input:checked]:text-selected-foreground has-[input:focus-visible]:outline-3 has-[input:focus-visible]:outline-offset-2 has-[input:focus-visible]:outline-ring",
        className,
      )}
    >
      <input
        type="radio"
        name={name}
        value={value}
        checked={checked}
        onChange={() => onChange(value)}
        className="absolute m-0 size-px opacity-0"
      />
      <span
        aria-hidden="true"
        className={cn("mb-2xs rounded-full border-2 border-rule bg-highlight", DISC[value] ?? "size-disc-8")}
      />
      <b className="text-body font-bold">{label}</b>
      {serves && (
        <small className="text-caption text-muted-foreground group-has-[input:checked]:text-selected-foreground">
          serves {serves}
        </small>
      )}
      <span className="font-display font-bold tabular-nums">from {price}</span>
    </label>
  );
}
