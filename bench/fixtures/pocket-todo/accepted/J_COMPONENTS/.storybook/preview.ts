// The app's stylesheet: the theme generated from tokens.json and the approved fonts (fonts.css),
// exactly as src/main.tsx loads them.
import "../src/styles/index.css";

import type { Preview } from "@storybook/react-vite";

import { followColorScheme } from "../src/lib/color-scheme";

// Light and dark, with the same `dark` class the app sets (storybook-components skill). By default
// the stories follow prefers-color-scheme, as the app does (src/main.tsx), so the design gates'
// dark runs render dark; the toolbar can pin light or dark.
let stopFollowing: (() => void) | undefined;

function applyTheme(theme: unknown) {
  stopFollowing?.();
  stopFollowing = undefined;
  if (theme === "light" || theme === "dark") {
    document.documentElement.classList.toggle("dark", theme === "dark");
  } else {
    stopFollowing = followColorScheme();
  }
}

const preview: Preview = {
  globalTypes: {
    theme: {
      description: "Colour scheme",
      toolbar: {
        title: "Theme",
        icon: "mirror",
        items: [
          { value: "system", title: "System (prefers-color-scheme)" },
          { value: "light", title: "Light" },
          { value: "dark", title: "Dark" },
        ],
        dynamicTitle: true,
      },
    },
  },
  initialGlobals: { theme: "system" },
  decorators: [
    (Story, context) => {
      applyTheme(context.globals.theme);
      return Story();
    },
  ],
};

export default preview;
