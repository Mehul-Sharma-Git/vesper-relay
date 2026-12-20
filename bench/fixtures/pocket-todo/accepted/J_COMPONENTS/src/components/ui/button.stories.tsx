import type { Meta, StoryObj } from "@storybook/react-vite";
import { userEvent } from "storybook/test";

import { Button } from "./button";

const meta = {
  title: "Components/Button",
  component: Button,
  args: { children: "Add", variant: "primary" },
} satisfies Meta<typeof Button>;

export default meta;
type Story = StoryObj<typeof meta>;

// Variants (components.json, Button.variant_use), each with its real label.
export const Primary: Story = { name: "primary", args: { variant: "primary", children: "Add" } };
export const Secondary: Story = { name: "secondary", args: { variant: "secondary", children: "Add list" } };
export const Destructive: Story = {
  name: "destructive",
  args: { variant: "destructive", children: "Delete list" },
};
export const Quiet: Story = { name: "quiet", args: { variant: "quiet", children: "Rename list" } };
export const QuietDanger: Story = {
  name: "quiet-danger",
  args: { variant: "quiet-danger", children: "Delete list" },
};
export const Filter: Story = {
  name: "filter",
  args: { variant: "filter", children: "Active", "aria-pressed": false },
};
export const RowDelete: Story = {
  name: "row-delete",
  args: { variant: "row-delete", children: "Delete", "aria-label": "Delete Send Q4 budget draft to Priya" },
};

// Sizes.
export const SizeDefault: Story = {
  name: "size default",
  args: { variant: "secondary", size: "default", children: "Cancel" },
};
export const SizeText: Story = {
  name: "size text",
  args: { variant: "quiet", size: "text", children: "Rename list" },
};

// States.
export const Default: Story = { name: "default" };
export const Hover: Story = {
  name: "hover",
  play: async ({ canvas }) => {
    await userEvent.hover(canvas.getByRole("button", { name: "Add" }));
  },
};
export const FocusVisible: Story = {
  name: "focus-visible",
  play: ({ canvas }) => {
    canvas.getByRole("button", { name: "Add" }).focus();
  },
};
export const Active: Story = {
  name: "active",
  play: async ({ canvas }) => {
    await userEvent.pointer({ keys: "[MouseLeft>]", target: canvas.getByRole("button", { name: "Add" }) });
  },
};
export const Pressed: Story = {
  name: "pressed (filter only, aria-pressed)",
  args: { variant: "filter", children: "All", "aria-pressed": true },
};
export const Busy: Story = {
  name: "busy (aria-disabled while its request is in flight)",
  args: { busy: true },
};
