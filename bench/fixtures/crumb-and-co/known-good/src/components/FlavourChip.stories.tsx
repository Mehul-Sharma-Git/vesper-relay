import type { Meta, StoryObj } from "@storybook/react-vite";
import { useState, type ReactNode } from "react";

import { flavours, focusFirst, narrow } from "./fixtures.stories";
import { FlavourChip } from "./FlavourChip";

export default { title: "Components/FlavourChip", component: FlavourChip } satisfies Meta<typeof FlavourChip>;
type Story = StoryObj;

function Group({ children }: { children: ReactNode }) {
  return (
    <fieldset className="m-0 min-w-0 border-0 p-0">
      <legend className="mb-sm p-0 font-display text-label">Flavour</legend>
      <div className="flex flex-wrap gap-xs">{children}</div>
    </fieldset>
  );
}

function Flavours({ initial }: { initial: string }) {
  const [flavour, setFlavour] = useState(initial);
  return (
    <Group>
      {flavours.map((item) => (
        <FlavourChip key={item.value} {...item} checked={item.value === flavour} onChange={setFlavour} />
      ))}
    </Group>
  );
}

const ignore = () => {};
const lemon = flavours[2]!;

export const Default: Story = { render: () => <Flavours initial={lemon.value} /> };
export const Unchecked: Story = {
  render: () => (
    <Group>
      <FlavourChip {...lemon} checked={false} onChange={ignore} />
    </Group>
  ),
};
export const Hover: Story = {
  render: () => (
    <Group>
      <span data-force="hover">
        <FlavourChip {...lemon} checked={false} onChange={ignore} />
      </span>
    </Group>
  ),
};
export const Checked: Story = {
  render: () => (
    <Group>
      <FlavourChip {...lemon} checked onChange={ignore} />
    </Group>
  ),
};
export const FocusVisible: Story = {
  name: "Focus visible",
  render: () => <Flavours initial={lemon.value} />,
  play: focusFirst("input:checked"),
};
export const LongName: Story = {
  name: "Long name (320 px)",
  render: () => (
    <div style={narrow}>
      <Group>
        <FlavourChip
          value="Rhubarb and blood orange with almond cream"
          label="Rhubarb and blood orange with almond cream"
          checked
          onChange={ignore}
        />
      </Group>
    </div>
  ),
};
