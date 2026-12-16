import type { Meta, StoryObj } from "@storybook/react-vite";

import { BakeShelf } from "./BakeShelf";
import { bakes, narrow } from "./fixtures.stories";

export default { title: "Components/BakeShelf", component: BakeShelf } satisfies Meta<typeof BakeShelf>;
type Story = StoryObj;

export const Default: Story = {
  name: "Default (switches at 900 px)",
  render: () => <BakeShelf categories={bakes} />,
};
export const Stacked: Story = { render: () => <BakeShelf categories={bakes} layout="stacked" /> };
export const ThreeColumns: Story = {
  name: "Three columns",
  render: () => <BakeShelf categories={bakes} layout="three-columns" />,
};
export const LongName: Story = {
  name: "Long name (320 px)",
  render: () => (
    <div style={narrow}>
      <BakeShelf categories={bakes} layout="stacked" />
    </div>
  ),
};
