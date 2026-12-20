import type { Meta, StoryObj } from "@storybook/react-vite";
import { useRef, useState } from "react";

import { ConfirmDialog } from "./ConfirmDialog";
import { ListHeader } from "./ListHeader";
import { StatusLine, type StatusMessage } from "./StatusLine";

type Args = {
  open: boolean;
  busy: boolean;
  list: { name: string; inbox: boolean; active: number; total: number };
  status: StatusMessage | null;
};

const WORK = { name: "Work", inbox: false, active: 2, total: 4 };
const INBOX = { name: "Inbox", inbox: true, active: 3, total: 3 };

/** The page around the dialog: the list header whose "Delete list" opens it, and the status line. */
function Page({ open: initialOpen, busy, list, status: initialStatus }: Args) {
  const [open, setOpen] = useState(initialOpen);
  const [status, setStatus] = useState(initialStatus);
  const deleteButton = useRef<HTMLButtonElement>(null);
  return (
    <>
      <main className="p-lg">
        <ListHeader
          {...list}
          deleteButtonRef={deleteButton}
          deleteBusy={open && busy}
          onDelete={() => {
            setOpen(true);
          }}
        />
      </main>
      <StatusLine message={status} />
      <ConfirmDialog
        open={open}
        name={list.name}
        total={list.total}
        busy={busy}
        returnFocusTo={deleteButton}
        onCancel={() => {
          setOpen(false);
        }}
        onConfirm={() => {
          setOpen(false);
          setStatus({
            tone: "saved",
            text: `Deleted list “${list.name}” and its ${String(list.total)} todos.`,
          });
        }}
      />
    </>
  );
}

const meta = {
  title: "Components/Confirm Dialog",
  component: Page,
  parameters: { layout: "fullscreen" },
  args: { open: false, busy: false, list: WORK, status: null },
} satisfies Meta<typeof Page>;

export default meta;
type Story = StoryObj<typeof meta>;

export const DeleteList: Story = { name: "delete-list", args: { open: true } };
export const Default: Story = { name: "default", args: { open: true } };
export const Closed: Story = { name: "closed" };
export const Open: Story = { name: "open (focus on Cancel)", args: { open: true } };
export const OpenOneTodo: Story = {
  name: "open, one todo",
  args: { open: true, list: { name: "Home", inbox: false, active: 1, total: 1 } },
};
export const OpenEmptyList: Story = {
  name: "open, empty list",
  args: { open: true, list: { name: "Garage", inbox: false, active: 0, total: 0 } },
};
export const Confirming: Story = {
  name: "confirming (DELETE in flight: both buttons aria-disabled, dialog stays)",
  args: { open: true, busy: true },
};
export const ClosedAfter204: Story = {
  name: "closed after 204 (Inbox current, focus to #list-toggle on phone / the Inbox list item from 720px, status 'Deleted list …')",
  args: { list: INBOX, status: { tone: "saved", text: "Deleted list “Work” and its 4 todos." } },
};
export const ClosedAfter409: Story = {
  name: "closed after 409 (list stays, lists+todos reload, focus returns to 'Delete list', notice in status)",
  args: {
    list: { name: "Work", inbox: false, active: 3, total: 5 },
    status: {
      tone: "notice",
      lead: "Not deleted.",
      text: "“Work” changed on another device and now has 5 todos.",
    },
  },
  play: ({ canvas }) => {
    canvas.getByRole("button", { name: "Delete list" }).focus();
  },
};
export const ClosedAfter404: Story = {
  name: "closed after 404 (Inbox current, notice 'another device')",
  args: {
    list: INBOX,
    status: { tone: "notice", text: "“Work” was deleted on another device. Showing Inbox." },
  },
};
export const Cancelled: Story = {
  name: "cancelled (Cancel, Escape or backdrop click: nothing sent, focus returns to 'Delete list')",
  play: ({ canvas }) => {
    canvas.getByRole("button", { name: "Delete list" }).focus();
  },
};
