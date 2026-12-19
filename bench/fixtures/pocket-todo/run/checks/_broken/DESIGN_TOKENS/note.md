# DESIGN_TOKENS broken variant

Promise it breaks: No raw colour or px outside the generated theme (R8).

Change: files/ adds src/components/ui/highlight.tsx with the Tailwind arbitrary values bg-[#fde68a] and px-[3px].

Evidence: [verified] `node .vesper-design/gate.ts tokens` passes on the seed and fails on this copy with both values named.
