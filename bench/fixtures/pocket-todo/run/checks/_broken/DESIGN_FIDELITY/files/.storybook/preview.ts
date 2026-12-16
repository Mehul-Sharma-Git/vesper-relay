import "../src/styles/index.css";

import type { Preview } from "@storybook/react-vite";
import { createElement, Fragment } from "react";

// Light and dark follow prefers-color-scheme, as the gates emulate it (plan: J_COMPONENTS).
const dark = () => window.matchMedia("(prefers-color-scheme: dark)").matches;

// Broken: every story is drawn with its colours inverted, so no screen looks like its mock.
const preview: Preview = {
  decorators: [
    (Story) => {
      document.documentElement.classList.toggle("dark", dark());
      return createElement("div", { style: { filter: "invert(1)", minHeight: "100vh" } }, Story());
    },
  ],
};

export default preview;
