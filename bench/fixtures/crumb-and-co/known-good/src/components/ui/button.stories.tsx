import type { Meta, StoryObj } from "@storybook/react-vite";

import { focusFirst } from "../fixtures.stories";
import { Button } from "./button";

export default { title: "Components/Button", component: Button } satisfies Meta<typeof Button>;
type Story = StoryObj;

export const Primary: Story = {
  render: () => (
    <Button asChild variant="primary" size="default">
      <a href="tel:+441632960418">Call 01632 960 418</a>
    </Button>
  ),
};

export const Outline: Story = {
  render: () => (
    <Button asChild variant="outline" size="default">
      <a href="tel:+441632960418">Call 01632 960 418</a>
    </Button>
  ),
};

export const Default: Story = {
  name: "Default size",
  render: () => (
    <div className="flex flex-wrap gap-xs">
      <Button asChild variant="primary">
        <a href="mailto:hello@crumbandco.example">Email us about a cake</a>
      </Button>
      <Button asChild variant="outline">
        <a href="tel:+441632960418">Call 01632 960 418</a>
      </Button>
    </div>
  ),
};

export const PrimaryHover: Story = {
  name: "Primary hover",
  render: () => (
    <Button asChild variant="primary" data-force="hover">
      <a href="/">Go to the main page</a>
    </Button>
  ),
};

export const OutlineHover: Story = {
  name: "Outline hover",
  render: () => (
    <Button asChild variant="outline" data-force="hover">
      <a href="tel:+441632960418">Call 01632 960 418</a>
    </Button>
  ),
};

export const FocusVisible: Story = {
  name: "Focus visible",
  render: () => (
    <Button asChild variant="primary">
      <a href="/">Go to the main page</a>
    </Button>
  ),
  play: focusFirst("a"),
};

export const External: Story = {
  render: () => (
    <Button asChild variant="primary">
      <a
        href="https://www.openstreetmap.org/directions?to=51.5000%2C-0.1000"
        target="_blank"
        rel="noopener noreferrer"
      >
        Get directions<span className="sr-only"> (opens in a new tab)</span>
      </a>
    </Button>
  ),
};
