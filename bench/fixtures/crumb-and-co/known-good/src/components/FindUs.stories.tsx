import type { Meta, StoryObj } from "@storybook/react-vite";

import { contact, directionsHref, map, walk } from "./fixtures.stories";
import { FindUs } from "./FindUs";

export default {
  title: "Components/FindUs",
  component: FindUs,
  decorators: [(Story) => <div className="max-w-main px-gutter">{Story()}</div>],
  parameters: { layout: "fullscreen" },
} satisfies Meta<typeof FindUs>;
type Story = StoryObj;

export const Stacked: Story = {
  render: () => (
    <FindUs contact={contact} walk={walk} directionsHref={directionsHref} map={map} layout="stacked" />
  ),
};
export const SideBySide: Story = {
  name: "Side by side",
  render: () => (
    <FindUs contact={contact} walk={walk} directionsHref={directionsHref} map={map} layout="side-by-side" />
  ),
};
export const Static: Story = {
  name: "Static (switches at 900 px)",
  render: () => <FindUs contact={contact} walk={walk} directionsHref={directionsHref} map={map} />,
};
