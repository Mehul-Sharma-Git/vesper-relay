import type { Meta, StoryObj } from "@storybook/react-vite";
import { useState } from "react";
import { userEvent } from "storybook/test";

import { Checkbox } from "./checkbox";

type Args = { checked: boolean; busy: boolean; title: string };

function Labelled({ checked: initial, busy, title }: Args) {
  const [checked, setChecked] = useState(initial);
  return (
    <div className="grid grid-cols-[2.125rem_minmax(0,1fr)] items-start">
      <Checkbox
        id="todo-1"
        checked={checked}
        busy={busy}
        onCheckedChange={(value) => {
          setChecked(value === true);
        }}
      />
      <label htmlFor="todo-1" className="min-h-target cursor-pointer py-[0.6875rem] text-todo">
        {title}
      </label>
    </div>
  );
}

const meta = {
  title: "Components/Checkbox",
  component: Labelled,
  args: { checked: false, busy: false, title: "Send Q4 budget draft to Priya" },
} satisfies Meta<typeof Labelled>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Round: Story = { name: "round" };
export const SizeDefault: Story = { name: "size default" };
export const Default: Story = { name: "default" };
export const Unchecked: Story = { name: "unchecked" };
export const Checked: Story = {
  name: "checked",
  args: { checked: true, title: "Book room for Thursday retro" },
};
export const Hover: Story = {
  name: "hover",
  play: async ({ canvas }) => {
    await userEvent.hover(canvas.getByRole("checkbox"));
  },
};
export const FocusVisible: Story = {
  name: "focus-visible",
  play: ({ canvas }) => {
    canvas.getByRole("checkbox").focus();
  },
};
export const Busy: Story = {
  name: "busy (PATCH in flight: aria-disabled, tick already shown)",
  args: { checked: true, busy: true },
};
