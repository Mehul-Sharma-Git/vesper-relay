import type { Meta, StoryObj } from "@storybook/react-vite";

import { Input } from "./input";
import { Label } from "./label";

const meta = {
  title: "Components/Label",
  component: Label,
  args: { htmlFor: "new-list", children: "New list" },
  render: (args) => (
    <div>
      <Label {...args} />
      <Input id="new-list" maxLength={40} autoComplete="off" />
    </div>
  ),
} satisfies Meta<typeof Label>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Default: Story = { name: "default" };
