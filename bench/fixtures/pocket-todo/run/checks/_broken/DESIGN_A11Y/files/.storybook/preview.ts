import "../src/styles/index.css";

import type { Preview } from "@storybook/react-vite";
import { createElement, Fragment } from "react";

// Light and dark follow prefers-color-scheme, as the gates emulate it (plan: J_COMPONENTS).
const dark = () => window.matchMedia("(prefers-color-scheme: dark)").matches;

// Broken: every story gets a text field with no label.
const preview: Preview = {
  decorators: [
    (Story) => {
      document.documentElement.classList.toggle("dark", dark());
      return createElement(Fragment, null, Story(), createElement("input", { type: "text", name: "note" }));
    },
  ],
};

export default preview;
