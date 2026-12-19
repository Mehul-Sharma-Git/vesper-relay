import type { Meta, StoryObj } from "@storybook/react-vite";

import { CakeSteps } from "./CakeSteps";

export default {
  title: "Components/CakeSteps",
  component: CakeSteps,
  decorators: [(Story) => <div className="max-w-measure">{Story()}</div>],
} satisfies Meta<typeof CakeSteps>;
type Story = StoryObj;

export const Static: Story = { render: () => <CakeSteps /> };
