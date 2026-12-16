import "../src/styles/index.css";

import type { Preview } from "@storybook/react-vite";

// Light and dark, with the same `dark` class the app sets (storybook-components skill).
const preview: Preview = {
  globalTypes: {
    theme: {
      description: "Colour scheme",
      toolbar: { title: "Theme", items: ["light", "dark"], dynamicTitle: true },
    },
  },
  initialGlobals: { theme: "light" },
  decorators: [
    (Story, context) => {
      document.documentElement.classList.toggle("dark", context.globals.theme === "dark");
      return Story();
    },
  ],
};

export default preview;
