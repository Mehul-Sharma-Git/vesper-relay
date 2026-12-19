import type { Meta, StoryObj } from "@storybook/react-vite";
import { useEffect, useState } from "react";

import type { OpeningStatus } from "@/lib/bakery-types";

import { closedAfter, closedAllDay, contact, focusFirst, openStatus } from "./fixtures.stories";
import { StatusStrip } from "./StatusStrip";

export default {
  title: "Components/StatusStrip",
  component: StatusStrip,
  parameters: { layout: "fullscreen" },
} satisfies Meta<typeof StatusStrip>;
type Story = StoryObj;

export const Open: Story = { render: () => <StatusStrip status={openStatus} contact={contact} /> };
export const Closed: Story = { render: () => <StatusStrip status={closedAfter} contact={contact} /> };
export const Neutral: Story = { render: () => <StatusStrip status={null} contact={contact} /> };

export const TwoLines: Story = {
  name: "Two lines (Monday, 320 px)",
  render: () => (
    <div style={{ maxWidth: "20rem" }}>
      <StatusStrip status={closedAllDay} contact={contact} />
    </div>
  ),
};

export const FocusVisible: Story = {
  name: "Focus visible (open strip)",
  render: () => <StatusStrip status={openStatus} contact={contact} />,
  play: focusFirst("a[href^='tel:']"),
};

function Hydrating() {
  const [status, setStatus] = useState<OpeningStatus | null>(null);
  useEffect(() => setStatus(openStatus), []);
  return <StatusStrip status={status} contact={contact} />;
}

/** Neutral in the server render, swapped to open on hydration without animation. */
export const Hydration: Story = { render: () => <Hydrating /> };
