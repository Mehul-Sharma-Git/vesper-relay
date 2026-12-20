import type { Meta, StoryObj } from "@storybook/react-vite";
import { useState } from "react";

import type { Filter } from "./copy";
import { FilterBar } from "./FilterBar";

type Args = { value: Filter; pending: boolean };

function Bar({ value: initial, pending }: Args) {
  const [value, setValue] = useState(initial);
  return <FilterBar value={value} onChange={setValue} pending={pending} />;
}

const meta = {
  title: "Components/Filter Bar",
  component: Bar,
  args: { value: "all", pending: false },
} satisfies Meta<typeof Bar>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Default: Story = { name: "default" };
export const AllPressed: Story = { name: "All pressed" };
export const ActivePressed: Story = { name: "Active pressed", args: { value: "active" } };
export const DonePressed: Story = { name: "Done pressed", args: { value: "done" } };
export const FocusVisible: Story = {
  name: "focus-visible",
  play: ({ canvas }) => {
    canvas.getByRole("button", { name: "Active" }).focus();
  },
};
export const RequestPending: Story = {
  name: "request pending (pressed state moves at once; only the latest filter's reply is rendered, acceptance C7)",
  args: { value: "done", pending: true },
};
