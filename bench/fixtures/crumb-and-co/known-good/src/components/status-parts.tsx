// The status dot and the status sentence StatusLine and StatusStrip share.
import type { OpeningStatus } from "@/lib/bakery-types";
import { cn } from "@/lib/utils";

/** Filled for open, a hollow ring for closed. On the primary strip the filled dot is mustard
 * with a ring; in the rail it is primary. */
export function StatusDot({ open, onPrimary = false }: { open: boolean; onPrimary?: boolean }) {
  return (
    <span
      aria-hidden="true"
      className={cn(
        "size-dot flex-none rounded-full",
        open ? (onPrimary ? "bg-highlight shadow-dot-ring" : "bg-primary") : "border-2 border-current",
      )}
    />
  );
}

/** "{headline}, {detail}": wraps only after the comma. */
export function StatusText({ status }: { status: OpeningStatus }) {
  return (
    <>
      {status.headline}, <span className="whitespace-nowrap">{status.detail}</span>
    </>
  );
}
