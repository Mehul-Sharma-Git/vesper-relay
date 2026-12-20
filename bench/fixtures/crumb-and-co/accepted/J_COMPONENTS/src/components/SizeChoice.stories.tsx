import type { Meta, StoryObj } from "@storybook/react-vite";
import { useState, type ReactNode } from "react";

import { focusFirst, sizes } from "./fixtures.stories";
import { SizeChoice } from "./SizeChoice";

export default { title: "Components/SizeChoice", component: SizeChoice } satisfies Meta<typeof SizeChoice>;
type Story = StoryObj;

function Group({ children }: { children: ReactNode }) {
  return (
    <fieldset className="m-0 min-w-0 border-0 p-0">
      <legend className="mb-sm p-0 font-display text-label">Size</legend>
      <div className="grid max-w-measure grid-cols-3 items-end gap-xs">{children}</div>
    </fieldset>
  );
}

function Sizes({ initial }: { initial: string }) {
  const [size, setSize] = useState(initial);
  return (
    <Group>
      {sizes.map((item) => (
        <SizeChoice key={item.value} {...item} checked={item.value === size} onChange={setSize} />
      ))}
    </Group>
  );
}

const ignore = () => {};
const eight = sizes[1]!;

export const Default: Story = { render: () => <Sizes initial="8" /> };
export const Unchecked: Story = {
  render: () => (
    <Group>
      <SizeChoice {...eight} checked={false} onChange={ignore} />
    </Group>
  ),
};
export const Hover: Story = {
  render: () => (
    <Group>
      <div data-force="hover">
        <SizeChoice {...eight} checked={false} onChange={ignore} />
      </div>
    </Group>
  ),
};
export const Checked: Story = {
  render: () => (
    <Group>
      <SizeChoice {...eight} checked onChange={ignore} />
    </Group>
  ),
};
export const FocusVisible: Story = {
  name: "Focus visible",
  render: () => <Sizes initial="8" />,
  play: focusFirst("input:checked"),
};
/** Server render: the checked attribute is in the HTML, so native radios check without script. */
export const NoJs: Story = {
  name: "No JS",
  render: () => (
    <Group>
      {sizes.map((item) => (
        <SizeChoice key={item.value} {...item} checked={item.value === "8"} onChange={ignore} />
      ))}
    </Group>
  ),
};
