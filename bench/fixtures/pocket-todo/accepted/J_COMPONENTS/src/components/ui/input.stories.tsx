import type { Meta, StoryObj } from "@storybook/react-vite";

import { DRAFT } from "@/components/fixtures/notebook";

import { Button } from "./button";
import { Input } from "./input";
import { Label } from "./label";

const meta = {
  title: "Components/Input",
  component: Input,
  args: { id: "new-todo", maxLength: 200, autoComplete: "off" },
  render: (args) => (
    <div>
      <Label htmlFor={args.id}>New todo</Label>
      <Input {...args} />
    </div>
  ),
} satisfies Meta<typeof Input>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Default: Story = { name: "default" };
export const Empty: Story = { name: "empty" };
export const Filled: Story = { name: "filled", args: { defaultValue: DRAFT } };
export const FocusVisible: Story = {
  name: "focus-visible",
  play: ({ canvas }) => {
    canvas.getByLabelText("New todo").focus();
  },
};
export const Invalid: Story = {
  name: "invalid",
  args: { "aria-invalid": true, "aria-describedby": "new-todo-error" },
  render: (args) => (
    <div>
      <Label htmlFor={args.id}>New todo</Label>
      <Input {...args} />
      <p id="new-todo-error" className="mt-xs text-meta font-medium text-destructive">
        Type a todo first.
      </p>
    </div>
  ),
};
export const Busy: Story = {
  name: "busy (form submitting; value kept)",
  args: { defaultValue: DRAFT },
  render: (args) => (
    <form
      aria-busy="true"
      onSubmit={(event) => {
        event.preventDefault();
      }}
    >
      <Label htmlFor={args.id}>New todo</Label>
      <div className="flex gap-xs">
        <Input {...args} />
        <Button type="submit" busy>
          Add
        </Button>
      </div>
    </form>
  ),
};
export const NewList: Story = {
  name: "instance #new-list",
  args: { id: "new-list", maxLength: 40 },
  render: (args) => (
    <div>
      <Label htmlFor={args.id}>New list</Label>
      <Input {...args} />
    </div>
  ),
};
export const RenameList: Story = {
  name: "instance #rename-list",
  args: { id: "rename-list", maxLength: 40, defaultValue: "Work" },
  render: (args) => (
    <div>
      <Label htmlFor={args.id}>List name</Label>
      <Input {...args} />
    </div>
  ),
};
