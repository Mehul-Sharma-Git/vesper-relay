import type { Meta, StoryObj } from "@storybook/react-vite";

import { NoticePill } from "./NoticePill";

export default { title: "Components/NoticePill", component: NoticePill } satisfies Meta<typeof NoticePill>;
type Story = StoryObj;

export const Notice: Story = { render: () => <NoticePill>At least 10 days' notice</NoticePill> };
export const Static: Story = { render: () => <NoticePill>At least 10 days' notice</NoticePill> };
