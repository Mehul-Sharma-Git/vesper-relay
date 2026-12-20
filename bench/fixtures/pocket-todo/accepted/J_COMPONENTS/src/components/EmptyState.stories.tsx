import type { Meta, StoryObj } from "@storybook/react-vite";

import { EmptyState } from "./EmptyState";

const meta = {
  title: "Components/Empty State",
  component: EmptyState,
  args: { variant: "empty-list" },
} satisfies Meta<typeof EmptyState>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Default: Story = { name: "default" };
export const EmptyList: Story = { name: "empty-list" };
export const EmptyFilterActive: Story = {
  name: "empty-filter (Active)",
  args: { variant: "empty-filter", filter: "active", list: "Work", total: 2 },
};
export const EmptyFilterDone: Story = {
  name: "empty-filter (Done)",
  args: { variant: "empty-filter", filter: "done", list: "Work", total: 1 },
};
