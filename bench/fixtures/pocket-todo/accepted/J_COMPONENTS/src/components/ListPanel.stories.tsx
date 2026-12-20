import type { Meta, StoryObj } from "@storybook/react-vite";
import { useState } from "react";

import { LISTS, WORK_ID } from "@/components/fixtures/notebook";

import { type ListSummary, ListPanel } from "./ListPanel";
import { StatusLine, type StatusMessage } from "./StatusLine";

type Args = {
  lists: ListSummary[];
  open: boolean;
  loading: boolean;
  addBusy: boolean;
  draft: string;
  status: StatusMessage | null;
};

function Panel({ lists: initial, open, loading, addBusy, draft: initialDraft, status }: Args) {
  const [lists, setLists] = useState(initial);
  const [current, setCurrent] = useState(WORK_ID);
  const [draft, setDraft] = useState(initialDraft);
  // From 720px the page puts the panel in its first column (design.md); the story does the same.
  return (
    <div className="wide:grid wide:grid-cols-[minmax(var(--spacing-panel),32%)_minmax(0,1fr)]">
      <ListPanel
        lists={lists}
        currentId={current}
        open={open}
        loading={loading}
        addBusy={addBusy}
        onSelect={setCurrent}
        newListValue={draft}
        onNewListValueChange={setDraft}
        onAddList={(name) => {
          if (!name.trim()) return;
          setLists((all) => [...all, { id: all.length + 1, name: name.trim(), active: 0 }]);
          setDraft("");
        }}
      />
      <StatusLine message={status} />
    </div>
  );
}

const meta = {
  title: "Components/List Panel",
  component: Panel,
  parameters: { layout: "fullscreen" },
  args: { lists: LISTS, open: false, loading: false, addBusy: false, draft: "", status: null },
} satisfies Meta<typeof Panel>;

export default meta;
type Story = StoryObj<typeof meta>;

// Variants: the laptop sidebar (from 720px) and the phone sheet (below 720px, open).
export const Sidebar: Story = { name: "sidebar (>=720px)" };
export const Sheet: Story = { name: "sheet (<720px, open)", args: { open: true } };

// States.
export const Default: Story = { name: "default", args: { open: true } };
export const ClosedPhone: Story = { name: "closed (phone)" };
export const OpenPhone: Story = { name: "open (phone)", args: { open: true } };
export const Loading: Story = {
  name: "loading (lists request pending: previous lists stay; no spinner)",
  args: { open: true, loading: true },
};
export const AddListBusy: Story = {
  name: "add-list busy",
  args: { open: true, addBusy: true, draft: "Garage" },
};
export const AddListDuplicate: Story = {
  name: "add-list duplicate (409: name kept in #new-list, notice in status)",
  args: { open: true, draft: "Home", status: { tone: "notice", text: "“Home” already exists." } },
};
export const LongNames: Story = {
  name: "long names wrap",
  args: {
    open: true,
    lists: [
      ...LISTS,
      { id: 5, name: "Kitchen renovation: quotes, permits and the electrician", active: 12 },
      { id: 6, name: "Łódź trip – Đorđe’s recommendations", active: 0 },
    ],
  },
};
