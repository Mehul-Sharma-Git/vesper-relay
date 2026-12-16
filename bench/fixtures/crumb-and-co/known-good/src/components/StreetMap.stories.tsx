import type { Meta, StoryObj } from "@storybook/react-vite";

import { map } from "./fixtures.stories";
import { StreetMap } from "./StreetMap";

export default { title: "Components/StreetMap", component: StreetMap } satisfies Meta<typeof StreetMap>;
type Story = StoryObj;

export const Phone: Story = { render: () => <StreetMap {...map} size="phone" /> };
export const Wide: Story = {
  render: () => (
    <div className="h-[20rem] max-w-main">
      <StreetMap {...map} size="wide" />
    </div>
  ),
};
/** The system theme (light unless the system or the toolbar says dark). */
export const Light: Story = { render: () => <StreetMap {...map} /> };
/** The map tokens under color.dark, forced with the dark class. */
export const Dark: Story = {
  render: () => (
    <div className="dark bg-background p-md">
      <StreetMap {...map} />
    </div>
  ),
};
