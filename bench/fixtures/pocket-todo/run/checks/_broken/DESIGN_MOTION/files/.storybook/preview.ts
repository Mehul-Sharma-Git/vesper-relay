import "../src/styles/index.css";

import type { Preview } from "@storybook/react-vite";
import { createElement, Fragment } from "react";

// Light and dark follow prefers-color-scheme, as the gates emulate it (plan: J_COMPONENTS).
const dark = () => window.matchMedia("(prefers-color-scheme: dark)").matches;

// Broken: a script animation that never checks prefers-reduced-motion (the CSS clamp cannot reach it).
const preview: Preview = {
  decorators: [
    (Story) => {
      document.documentElement.classList.toggle("dark", dark());
      requestAnimationFrame(() =>
        document.body.animate([{ transform: "translateY(0)" }, { transform: "translateY(0.5rem)" }], {
          duration: 800,
          iterations: Infinity,
          direction: "alternate",
        }),
      );
      return createElement(Fragment, null, Story());
    },
  ],
};

export default preview;
