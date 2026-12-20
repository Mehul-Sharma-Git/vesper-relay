import type { Meta, StoryObj } from "@storybook/react-vite";

import { narrow, week } from "./fixtures.stories";
import { WeekStrip } from "./WeekStrip";

export default {
  title: "Components/WeekStrip",
  component: WeekStrip,
  decorators: [(Story) => <div className="max-w-measure">{Story()}</div>],
} satisfies Meta<typeof WeekStrip>;
type Story = StoryObj;

export const SevenColumns: Story = {
  name: "Seven columns",
  render: () => <WeekStrip days={week} today="Thursday" columns="seven" />,
};
export const FourColumns: Story = {
  name: "Four columns (below 360 px)",
  render: () => (
    <div style={narrow}>
      <WeekStrip days={week} today="Thursday" />
    </div>
  ),
};
export const NoToday: Story = { name: "No today", render: () => <WeekStrip days={week} today={null} /> };
export const Today: Story = { render: () => <WeekStrip days={week} today="Thursday" /> };
export const TodayClosed: Story = {
  name: "Today closed",
  render: () => <WeekStrip days={week} today="Monday" />,
};
