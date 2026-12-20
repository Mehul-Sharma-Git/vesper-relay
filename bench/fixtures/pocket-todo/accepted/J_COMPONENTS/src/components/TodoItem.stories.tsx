import type { Meta, StoryObj } from "@storybook/react-vite";
import { useState } from "react";

import { TODOS } from "@/components/fixtures/notebook";

import { StatusLine, type StatusMessage } from "./StatusLine";
import { TodoItem } from "./TodoItem";

type Todo = { id: number; title: string; done: boolean };
type Args = { todos: Todo[]; busy?: "toggling" | "deleting"; status: StatusMessage | null };

function Rows({ todos: initial, busy, status }: Args) {
  const [todos, setTodos] = useState(initial);
  return (
    <>
      <main className="p-lg">
        <ul>
          {todos.map((todo, index) => (
            <TodoItem
              key={todo.id}
              {...todo}
              busy={index === 0 ? busy : undefined}
              onDoneChange={(done) => {
                setTodos((all) => all.map((item) => (item.id === todo.id ? { ...item, done } : item)));
              }}
              onDelete={() => {
                setTodos((all) => all.filter((item) => item.id !== todo.id));
              }}
            />
          ))}
        </ul>
      </main>
      <StatusLine message={status} />
    </>
  );
}

const [first, second, long, fourth] = TODOS as [Todo, Todo, Todo, Todo];

const meta = {
  title: "Components/Todo Item",
  component: Rows,
  parameters: { layout: "fullscreen" },
  args: { todos: [first], status: null },
} satisfies Meta<typeof Rows>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Default: Story = { name: "default", args: { todos: [first, second, long, fourth] } };
export const Active: Story = { name: "active" };
export const Done: Story = { name: "done", args: { todos: [second] } };
export const LongTitle: Story = {
  name: "long-title (wraps; Delete stays top-right)",
  args: { todos: [long] },
};
export const Toggling: Story = {
  name: "toggling (PATCH in flight)",
  args: { todos: [{ ...first, done: true }], busy: "toggling" },
};
export const Deleting: Story = {
  name: "deleting (DELETE in flight: row stays until 204, then removed; no confirmation)",
  args: { busy: "deleting" },
};
export const Gone: Story = {
  name: "gone (404: list reloads, row disappears, notice in status)",
  args: {
    todos: [second, long, fourth],
    status: { tone: "notice", text: "“Send Q4 budget draft to Priya” was deleted on another device." },
  },
};
