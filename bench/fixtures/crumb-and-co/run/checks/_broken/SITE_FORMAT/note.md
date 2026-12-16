# SITE_FORMAT: broken variant

Promise broken: Every file is in Prettier's format (R5).

Change: Re-indents one line of src/lib/utils.ts and adds spaces inside the call parentheses: same behaviour, not Prettier's output.

Evidence: Not run here (no node_modules). [inferred] Prettier 3 prints `twMerge(clsx(inputs))` with two-space indent, so --check fails.
