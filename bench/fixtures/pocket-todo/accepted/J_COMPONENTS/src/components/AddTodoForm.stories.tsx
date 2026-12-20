import type { Meta, StoryObj } from "@storybook/react-vite";
import { useState } from "react";

import { DRAFT } from "@/components/fixtures/notebook";

import { AddTodoForm } from "./AddTodoForm";
import { EMPTY_TITLE_MESSAGE } from "./copy";
import { StatusLine, type StatusMessage } from "./StatusLine";

type Args = { value: string; busy: boolean; error: string | null; status: StatusMessage | null };

function Form({ value: initial, busy, error: initialError, status: initialStatus }: Args) {
  const [value, setValue] = useState(initial);
  const [error, setError] = useState(initialError);
  const [status, setStatus] = useState(initialStatus);
  return (
    <>
      <main className="p-lg">
        <AddTodoForm
          value={value}
          busy={busy}
          error={error}
          onValueChange={(next) => {
            setValue(next);
            setError(null);
          }}
          onInvalid={() => {
            setError(EMPTY_TITLE_MESSAGE);
            setStatus({ tone: "error", text: EMPTY_TITLE_MESSAGE });
          }}
          onAdd={(title) => {
            setValue("");
            setStatus({ tone: "saved", text: `Saved “${title}”.` });
          }}
        />
      </main>
      <StatusLine message={status} />
    </>
  );
}

const meta = {
  title: "Components/Add Todo Form",
  component: Form,
  parameters: { layout: "fullscreen" },
  args: { value: "", busy: false, error: null, status: null },
} satisfies Meta<typeof Form>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Default: Story = { name: "default" };
export const Empty: Story = { name: "empty" };
export const Typing: Story = {
  name: "typing",
  args: { value: "Call the plumber" },
  play: ({ canvas }) => {
    canvas.getByLabelText("New todo").focus();
  },
};
export const Busy: Story = {
  name: "busy (POST in flight: Add aria-disabled, value kept)",
  args: { value: DRAFT, busy: true },
};
export const Invalid: Story = {
  name: "invalid (empty or whitespace title: nothing sent)",
  args: { error: EMPTY_TITLE_MESSAGE, status: { tone: "error", text: EMPTY_TITLE_MESSAGE } },
  play: ({ canvas }) => {
    canvas.getByLabelText("New todo").focus();
  },
};
export const NetworkFailed: Story = {
  name: "network-failed (draft kept, one POST only, error in status)",
  args: {
    value: DRAFT,
    status: {
      tone: "error",
      lead: "Not saved.",
      text: "Couldn’t reach the laptop. Your todo is still in the box; press Add to try again.",
    },
  },
};
export const ListGone: Story = {
  name: "list-gone (404: Inbox current, draft kept, not posted, notice in status)",
  args: {
    value: DRAFT,
    status: {
      tone: "notice",
      text: "“Home” was deleted on another device. Showing Inbox; your todo is still in the box.",
    },
  },
};
