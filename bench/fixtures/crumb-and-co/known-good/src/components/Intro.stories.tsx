import type { Meta, StoryObj } from "@storybook/react-vite";

import { lead, tagline } from "./fixtures.stories";
import { Intro } from "./Intro";

export default { title: "Components/Intro", component: Intro } satisfies Meta<typeof Intro>;
type Story = StoryObj;

export const Static: Story = { render: () => <Intro title={tagline} lead={lead} /> };
