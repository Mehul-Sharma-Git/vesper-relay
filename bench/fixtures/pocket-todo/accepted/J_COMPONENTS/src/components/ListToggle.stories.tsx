import type { Meta, StoryObj } from "@storybook/react-vite";
import { useRef, useState } from "react";

import { LISTS, LONG_LIST_NAME, WORK_ID } from "@/components/fixtures/notebook";

import { ListPanel } from "./ListPanel";
import { ListToggle } from "./ListToggle";

type Args = { name: string; expanded: boolean };

/** The masthead as the app lays it out: the toggle, then the #list-panel it controls. */
function Masthead({ name, expanded: initial }: Args) {
  const [expanded, setExpanded] = useState(initial);
  const [draft, setDraft] = useState("");
  const toggle = useRef<HTMLButtonElement>(null);
  const current = LISTS.find((list) => list.name === name)?.id ?? WORK_ID;
  return (
    <>
      <header className="px-lg pt-md">
        <p className="text-eyebrow text-muted-foreground uppercase">Pocket Todo</p>
        <ListToggle
          ref={toggle}
          name={name}
          expanded={expanded}
          onToggle={() => {
            setExpanded((open) => !open);
          }}
        />
      </header>
      <ListPanel
        lists={LISTS}
        currentId={current}
        open={expanded}
        onSelect={() => {
          setExpanded(false);
          toggle.current?.focus();
        }}
        onClose={() => {
          setExpanded(false);
          toggle.current?.focus();
        }}
        newListValue={draft}
        onNewListValueChange={setDraft}
        onAddList={() => {
          setDraft("");
        }}
      />
    </>
  );
}

const meta = {
  title: "Components/List Toggle",
  component: Masthead,
  parameters: { layout: "fullscreen" },
  args: { name: "Work", expanded: false },
} satisfies Meta<typeof Masthead>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Default: Story = { name: "default" };
export const Collapsed: Story = { name: "collapsed" };
export const Expanded: Story = { name: "expanded", args: { expanded: true } };
export const FocusVisible: Story = {
  name: "focus-visible",
  play: ({ canvas }) => {
    canvas.getByRole("button", { name: "List: Work" }).focus();
  },
};
export const LongName: Story = { name: "long-name (wraps to 2-3 lines)", args: { name: LONG_LIST_NAME } };
