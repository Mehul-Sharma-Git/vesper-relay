import type { Meta, StoryObj } from "@storybook/react-vite";

import { contact, focusFirst } from "./fixtures.stories";
import { SectionNav } from "./SectionNav";
import { StatusStrip } from "./StatusStrip";

export default { title: "Components/SectionNav", component: SectionNav } satisfies Meta<typeof SectionNav>;
type Story = StoryObj;

export const Default: Story = { name: "Default (switches at 900 px)", render: () => <SectionNav /> };
export const Narrow: Story = { render: () => <SectionNav variant="narrow" /> };
export const Wide: Story = { render: () => <SectionNav variant="wide" /> };
export const Hover: Story = {
  name: "Hover (underline)",
  render: () => (
    <div data-force="hover">
      <SectionNav variant="narrow" />
    </div>
  ),
};
export const FocusVisible: Story = {
  name: "Focus visible",
  render: () => <SectionNav variant="narrow" />,
  play: focusFirst("a"),
};

/** The jump targets sit below the sticky strip: html's scroll-padding keeps them in view. */
export const ScrollPadding: Story = {
  name: "Scroll padding",
  parameters: { layout: "fullscreen" },
  render: () => (
    <div>
      <StatusStrip status={null} contact={contact} />
      <div className="px-gutter">
        <SectionNav variant="narrow" />
        {(["hours", "find", "cakes"] as const).map((id) => (
          <section key={id} id={id} aria-label={id} className="min-h-[50vh] border-t-2 border-rule pt-md">
            <p className="font-display text-title-lg">#{id}</p>
          </section>
        ))}
      </div>
    </div>
  ),
};
