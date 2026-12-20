import type { Meta, StoryObj } from "@storybook/react-vite";

import { contact, tagline, week } from "./fixtures.stories";
import { SiteFooter } from "./SiteFooter";

export default { title: "Components/SiteFooter", component: SiteFooter } satisfies Meta<typeof SiteFooter>;
type Story = StoryObj;

export const Stacked: Story = {
  render: () => <SiteFooter days={week} contact={contact} tagline={tagline} layout="stacked" />,
};
export const ThreeColumns: Story = {
  name: "Three columns",
  render: () => <SiteFooter days={week} contact={contact} tagline={tagline} layout="three-columns" />,
};
export const Static: Story = {
  name: "Static (switches at 900 px)",
  render: () => <SiteFooter days={week} contact={contact} tagline={tagline} />,
};
