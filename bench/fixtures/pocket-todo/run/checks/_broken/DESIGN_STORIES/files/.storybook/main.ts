import type { StorybookConfig } from "@storybook/react-vite";

// Broken: only Button's stories are built, so every other component in components.json has none.
const config: StorybookConfig = {
  stories: ["../src/components/ui/button.stories.tsx"],
  framework: { name: "@storybook/react-vite", options: {} },
  core: { disableTelemetry: true },
};

export default config;
