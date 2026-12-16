import type { Meta, StoryObj } from "@storybook/react-vite";

import { contact } from "./fixtures.stories";
import { NotFoundMessage } from "./NotFoundMessage";

export default {
  title: "Components/NotFoundMessage",
  component: NotFoundMessage,
} satisfies Meta<typeof NotFoundMessage>;
type Story = StoryObj;

export const Static: Story = { render: () => <NotFoundMessage contact={contact} /> };
