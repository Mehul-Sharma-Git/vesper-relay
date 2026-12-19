import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { useId, useState } from "react";

import { Button } from "@/components/ui/button";

/** A React island: a disclosure that animates open with Motion, or appears at once when the
 * visitor prefers reduced motion. */
export function Details() {
  const [open, setOpen] = useState(false);
  const reduce = useReducedMotion();
  const panel = useId();
  return (
    <div className="space-y-sm">
      <Button
        variant="outline"
        aria-expanded={open}
        aria-controls={panel}
        onClick={() => {
          setOpen((value) => !value);
        }}
      >
        {open ? "Hide details" : "Show details"}
      </Button>
      <AnimatePresence initial={false}>
        {open && (
          <motion.div
            id={panel}
            initial={reduce ? false : { opacity: 0, y: -4 }}
            animate={{ opacity: 1, y: 0 }}
            exit={reduce ? { opacity: 0, transition: { duration: 0 } } : { opacity: 0, y: -4 }}
            transition={{ duration: 0.2, ease: [0.2, 0, 0, 1] }}
            className="rounded-md border p-md shadow-raised"
          >
            Static pages, React islands where they are needed, and one theme from tokens.json.
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
