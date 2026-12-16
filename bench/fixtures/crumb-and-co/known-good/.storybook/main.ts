// Storybook for the React components in src/components (storybook-components skill). Only the
// approved packages (storybook, @storybook/react-vite, vite): no add-ons.
import { fileURLToPath } from "node:url";
import type { StorybookConfig } from "@storybook/react-vite";
import tailwindcss from "@tailwindcss/vite";

const config: StorybookConfig = {
  framework: { name: "@storybook/react-vite", options: {} },
  stories: ["../src/components/**/*.stories.tsx"],
  addons: [],
  // The self-hosted fonts, served at /fonts/ as on the site.
  staticDirs: ["../public"],
  core: { disableTelemetry: true, disableWhatsNewNotifications: true },
  viteFinal: async (vite) => ({
    ...vite,
    plugins: [...(vite.plugins ?? []), tailwindcss()],
    resolve: {
      ...vite.resolve,
      alias: { ...(vite.resolve?.alias ?? {}), "@": fileURLToPath(new URL("../src", import.meta.url)) },
    },
  }),
};

export default config;
