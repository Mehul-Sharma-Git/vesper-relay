import type { Meta, StoryObj } from "@storybook/react-vite";

import { contact, shortWalk, week } from "./fixtures.stories";
import { NotFoundVisit } from "./NotFoundVisit";

export default { title: "Components/NotFoundVisit", component: NotFoundVisit } satisfies Meta<
  typeof NotFoundVisit
>;
type Story = StoryObj;

export const Stacked: Story = {
  name: "Stacked (below 900 px, under the message)",
  render: () => (
    <div className="max-w-measure">
      <NotFoundVisit days={week} contact={contact} walk={shortWalk} />
    </div>
  ),
};
export const Side: Story = {
  name: "Side (from 900 px, the 5fr column)",
  render: () => (
    <div className="grid grid-cols-[7fr_5fr] gap-2xl">
      <div />
      <NotFoundVisit days={week} contact={contact} walk={shortWalk} />
    </div>
  ),
};
export const Static: Story = {
  render: () => <NotFoundVisit days={week} contact={contact} walk={shortWalk} />,
};
