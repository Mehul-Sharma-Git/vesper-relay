import type { Meta, StoryObj } from "@storybook/react-vite";
import { useEffect, useState } from "react";

import type { OpeningStatus } from "@/lib/bakery-types";

import { closedAfter, closedAllDay, contact, openStatus } from "./fixtures.stories";
import { StatusLine } from "./StatusLine";

export default {
  title: "Components/StatusLine",
  component: StatusLine,
  decorators: [(Story) => <div className="max-w-rail">{Story()}</div>],
} satisfies Meta<typeof StatusLine>;
type Story = StoryObj;

export const Open: Story = { render: () => <StatusLine status={openStatus} contact={contact} /> };
export const Closed: Story = { render: () => <StatusLine status={closedAfter} contact={contact} /> };
export const ClosedToday: Story = {
  name: "Closed today (Monday)",
  render: () => <StatusLine status={closedAllDay} contact={contact} />,
};
export const Neutral: Story = { render: () => <StatusLine status={null} contact={contact} /> };

function Hydrating() {
  const [status, setStatus] = useState<OpeningStatus | null>(null);
  useEffect(() => setStatus(openStatus), []);
  return <StatusLine status={status} contact={contact} />;
}

/** Neutral in the server render, then open once the island computes the status; no animation. */
export const Hydration: Story = { render: () => <Hydrating /> };

function Refreshing() {
  const [status, setStatus] = useState<OpeningStatus>(openStatus);
  useEffect(() => {
    const timer = setInterval(() => setStatus((now) => (now.open ? closedAfter : openStatus)), 60_000);
    return () => clearInterval(timer);
  }, []);
  return <StatusLine status={status} contact={contact} />;
}

/** Re-evaluated every 60 s, silently: no live region. */
export const Refresh: Story = { render: () => <Refreshing /> };
