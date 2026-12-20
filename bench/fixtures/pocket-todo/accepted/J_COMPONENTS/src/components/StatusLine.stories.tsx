import type { Meta, StoryObj } from "@storybook/react-vite";

import { StatusLine } from "./StatusLine";

const meta = {
  title: "Components/Status Line",
  component: StatusLine,
  parameters: { layout: "fullscreen" },
  args: { message: null },
} satisfies Meta<typeof StatusLine>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Default: Story = {
  name: "default",
  args: { message: { tone: "saved", text: "Saved “Send Q4 budget draft to Priya”." } },
};
export const Empty: Story = { name: "empty" };
export const Saved: Story = {
  name: "saved",
  args: { message: { tone: "saved", text: "Saved “Send Q4 budget draft to Priya”." } },
};
export const SavedListDeleted: Story = {
  name: "saved, list deleted",
  args: { message: { tone: "saved", text: "Deleted list “Work” and its 4 todos." } },
};
export const Notice: Story = {
  name: "notice",
  args: {
    message: {
      tone: "notice",
      lead: "Not deleted.",
      text: "“Work” changed on another device and now has 5 todos.",
    },
  },
};
export const NoticeAlready: Story = {
  name: "notice, already",
  args: { message: { tone: "notice", text: "“Garage” already exists." } },
};
export const ErrorTone: Story = {
  name: "error",
  args: {
    message: {
      tone: "error",
      lead: "Not saved.",
      text: "Couldn’t reach the laptop. Your todo is still in the box; press Add to try again.",
    },
  },
};
export const ErrorServer: Story = {
  name: "error, server",
  args: {
    message: {
      tone: "error",
      lead: "Not saved.",
      text: "Something went wrong on the laptop. Your todo is still in the box.",
    },
  },
};
