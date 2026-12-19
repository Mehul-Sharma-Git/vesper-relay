# DESIGN_FIDELITY broken variant

Promise it breaks: Each screen matches its approved mock within 5% (R8).

Change: files/.storybook/preview.ts draws every story with filter: invert(1).

Evidence: [verified] mechanism: the gate's fidelity() gives 0% difference for the approved main mock against itself and about 99% with the inversion.
