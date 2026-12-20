// Loads the generated theme (the Tailwind entry, themed from tokens.json) and adds a theme switch
// to the toolbar. "System" follows prefers-color-scheme, as the site does with JavaScript off;
// "Light" and "Dark" force a theme with the same `dark` class the site's script sets.
import type { Decorator, Preview } from "@storybook/react-vite";
import { useEffect } from "react";

import "../src/styles/global.css";

const withTheme: Decorator = (Story, context) => {
  const theme = String(context.globals["theme"] ?? "system");
  useEffect(() => {
    const root = document.documentElement;
    if (theme === "system") return;
    root.classList.toggle("dark", theme === "dark");
    root.classList.toggle("light", theme === "light");
    return () => {
      root.classList.remove("dark", "light");
    };
  }, [theme]);
  return <Story />;
};

const preview: Preview = {
  globalTypes: {
    theme: {
      description: "Colour theme",
      toolbar: {
        title: "Theme",
        icon: "mirror",
        items: [
          { value: "system", title: "System" },
          { value: "light", title: "Light" },
          { value: "dark", title: "Dark" },
        ],
        dynamicTitle: true,
      },
    },
  },
  initialGlobals: { theme: "system" },
  decorators: [withTheme],
  parameters: {
    layout: "padded",
    controls: { matchers: { color: /(background|color)$/i } },
  },
  tags: [],
};

export default preview;
