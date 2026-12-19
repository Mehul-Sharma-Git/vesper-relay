import type { Meta, StoryObj } from "@storybook/react-vite";

import { focusFirst } from "./fixtures.stories";
import { SkipLink } from "./SkipLink";

export default {
  title: "Components/SkipLink",
  component: SkipLink,
  decorators: [
    (Story) => (
      <div className="relative min-h-control-lg">
        {Story()}
        <main id="main" tabIndex={-1}>
          <p>The page's main content.</p>
        </main>
      </div>
    ),
  ],
} satisfies Meta<typeof SkipLink>;
type Story = StoryObj;

export const Hidden: Story = { render: () => <SkipLink /> };
export const FocusVisible: Story = {
  name: "Focus visible",
  render: () => <SkipLink />,
  play: focusFirst("a"),
};
