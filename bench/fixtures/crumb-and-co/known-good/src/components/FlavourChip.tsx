// components.json FlavourChip: one flavour pill over a visually hidden native radio; a tick marks
// the checked chip by shape as well as colour.
import type { Flavour } from "@/lib/bakery-types";
import { cn } from "@/lib/utils";

export interface FlavourChipProps extends Flavour {
  checked: boolean;
  onChange: (value: string) => void;
  /** The radio group's name. */
  name?: string;
  className?: string;
}

export function FlavourChip({
  value,
  label,
  checked,
  onChange,
  name = "flavour",
  className,
}: FlavourChipProps) {
  return (
    <label
      className={cn(
        "group relative inline-flex min-h-control cursor-pointer items-center gap-xs rounded-full border-2 border-control bg-surface px-md py-2xs leading-[1.25] font-bold transition-[background-color,border-color] duration-fast ease-enter hov:border-rule has-[input:checked]:border-rule has-[input:checked]:bg-selected has-[input:checked]:text-selected-foreground has-[input:focus-visible]:outline-3 has-[input:focus-visible]:outline-offset-2 has-[input:focus-visible]:outline-ring",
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
      <svg
        aria-hidden="true"
        width="16"
        height="16"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth={3}
        strokeLinecap="round"
        strokeLinejoin="round"
        className="hidden flex-none group-has-[input:checked]:inline"
      >
        <path d="M5 12l5 5L20 7" />
      </svg>
      {label}
    </label>
  );
}
