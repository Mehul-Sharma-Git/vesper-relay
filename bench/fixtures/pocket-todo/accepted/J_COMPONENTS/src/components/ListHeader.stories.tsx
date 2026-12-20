import type { Meta, StoryObj } from "@storybook/react-vite";
import { useState } from "react";

import { ListHeader } from "./ListHeader";
import { StatusLine, type StatusMessage } from "./StatusLine";

type Args = {
  name: string;
  inbox: boolean;
  active: number;
  total: number;
  renameOpen: boolean;
  renameValue: string;
  renameBusy: boolean;
  status: StatusMessage | null;
};

function Header({
  name: initialName,
  renameOpen: initialOpen,
  renameValue,
  status: initialStatus,
  ...args
}: Args) {
  const [name, setName] = useState(initialName);
  const [open, setOpen] = useState(initialOpen);
  const [value, setValue] = useState(renameValue);
  const [status, setStatus] = useState(initialStatus);
  return (
    <>
      <main className="p-lg">
        <ListHeader
          {...args}
          name={name}
          renameOpen={open}
          renameValue={value}
          onRenameValueChange={setValue}
          onRenameStart={() => {
            setValue(name);
            setOpen(true);
          }}
          onRenameCancel={() => {
            setOpen(false);
          }}
          onRenameSave={(typed) => {
            setName(typed.trim());
            setOpen(false);
            setStatus({ tone: "saved", text: `Renamed to “${typed.trim()}”.` });
          }}
        />
      </main>
      <StatusLine message={status} />
    </>
  );
}

const meta = {
  title: "Components/List Header",
  component: Header,
  parameters: { layout: "fullscreen" },
  args: {
    name: "Work",
    inbox: false,
    active: 2,
    total: 4,
    renameOpen: false,
    renameValue: "Work",
    renameBusy: false,
    status: null,
  },
} satisfies Meta<typeof Header>;

export default meta;
type Story = StoryObj<typeof meta>;

// Variants.
export const List: Story = { name: "list" };
export const Inbox: Story = {
  name: "inbox (no actions)",
  args: { name: "Inbox", inbox: true, active: 3, total: 3 },
};

// States.
export const Default: Story = { name: "default" };
export const Actions: Story = { name: "actions" };
export const NoTodos: Story = { name: "actions, no todos yet", args: { name: "Home", active: 0, total: 0 } };
export const RenameOpen: Story = {
  name: "rename-open",
  args: { renameOpen: true },
  play: ({ canvas }) => {
    const input = canvas.getByLabelText<HTMLInputElement>("List name");
    input.focus();
    input.select();
  },
};
export const RenameBusy: Story = {
  name: "rename-busy",
  args: { renameOpen: true, renameValue: "Office", renameBusy: true },
};
export const RenameDuplicate: Story = {
  name: "rename-duplicate (409 'already': input keeps the typed text, notice in status, focus stays in input)",
  args: {
    renameOpen: true,
    renameValue: "Home",
    status: { tone: "notice", text: "“Home” already exists." },
  },
  play: ({ canvas }) => {
    canvas.getByLabelText("List name").focus();
  },
};
export const RenameGone: Story = {
  name: "rename-gone (404: Inbox becomes current, typed text kept per design.md, notice 'another device')",
  args: {
    name: "Inbox",
    inbox: true,
    active: 3,
    total: 3,
    status: { tone: "notice", text: "“Work” was deleted on another device. Showing Inbox." },
  },
};
