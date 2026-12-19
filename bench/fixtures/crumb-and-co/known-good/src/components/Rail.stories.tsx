import type { Meta, StoryObj } from "@storybook/react-vite";

import { closedAllDay, contact, openStatus, week } from "./fixtures.stories";
import { Rail } from "./Rail";

export default {
  title: "Components/Rail",
  component: Rail,
  parameters: { layout: "fullscreen" },
  decorators: [(Story) => <div className="w-rail">{Story()}</div>],
} satisfies Meta<typeof Rail>;
type Story = StoryObj;

export const Default: Story = {
  name: "Default (server render)",
  render: () => <Rail days={week} today={null} status={null} contact={contact} />,
};
export const FollowsStatusOpen: Story = {
  name: "Follows status: open, Thursday",
  render: () => <Rail days={week} today="Thursday" status={openStatus} contact={contact} />,
};
export const FollowsStatusClosed: Story = {
  name: "Follows status: closed all day, Monday",
  render: () => <Rail days={week} today="Monday" status={closedAllDay} contact={contact} />,
};
