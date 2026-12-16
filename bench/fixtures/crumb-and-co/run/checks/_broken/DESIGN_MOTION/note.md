# DESIGN_MOTION: broken variant

Promise broken: Under prefers-reduced-motion only motion.json's fallbacks run (R4).

Change: Removes global.css's reduced-motion block and puts Tailwind's looping `animate-pulse` on the h1.

Evidence: [verified] a looping h1 animation added to the approved mock fails the motion gate with this config.json (`repeats forever`, 4 problems).
