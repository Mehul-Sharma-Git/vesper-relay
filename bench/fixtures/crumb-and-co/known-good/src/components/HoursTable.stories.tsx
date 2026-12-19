import type { Meta, StoryObj } from "@storybook/react-vite";

import { week } from "./fixtures.stories";
import { HoursTable } from "./HoursTable";

export default {
  title: "Components/HoursTable",
  component: HoursTable,
  decorators: [(Story) => <div className="max-w-rail">{Story()}</div>],
} satisfies Meta<typeof HoursTable>;
type Story = StoryObj;

export const NoToday: Story = { name: "No today", render: () => <HoursTable days={week} today={null} /> };
export const Today: Story = { render: () => <HoursTable days={week} today="Thursday" /> };
export const TodayClosed: Story = {
  name: "Today closed",
  render: () => <HoursTable days={week} today="Monday" />,
};
