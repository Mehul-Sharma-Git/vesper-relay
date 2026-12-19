import type { Meta, StoryObj } from "@storybook/react-vite";

import { narrow } from "./fixtures.stories";
import { SiteHeader } from "./SiteHeader";

export default { title: "Components/SiteHeader", component: SiteHeader } satisfies Meta<typeof SiteHeader>;
type Story = StoryObj;

export const Page: Story = { render: () => <SiteHeader variant="page" /> };
export const NotFound: Story = { name: "Not found", render: () => <SiteHeader variant="not-found" /> };
export const Narrow: Story = {
  name: "Narrow (320 px)",
  render: () => (
    <div style={narrow}>
      <SiteHeader variant="page" />
    </div>
  ),
};
