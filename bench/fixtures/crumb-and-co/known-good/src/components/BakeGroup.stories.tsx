import type { Meta, StoryObj } from "@storybook/react-vite";

import { BakeGroup } from "./BakeGroup";
import { bakes } from "./fixtures.stories";

export default {
  title: "Components/BakeGroup",
  component: BakeGroup,
  decorators: [(Story) => <div className="max-w-measure">{Story()}</div>],
} satisfies Meta<typeof BakeGroup>;
type Story = StoryObj;

export const Default: Story = { render: () => <BakeGroup category={bakes[0]!} /> };
export const Narrow: Story = {
  name: "Narrow (descriptor wraps)",
  render: () => (
    <div style={{ maxWidth: "12rem" }}>
      <BakeGroup category={bakes[0]!} />
    </div>
  ),
};
export const SingleItem: Story = {
  name: "Single item",
  render: () => <BakeGroup category={{ ...bakes[2]!, items: bakes[2]!.items.slice(1) }} />,
};
