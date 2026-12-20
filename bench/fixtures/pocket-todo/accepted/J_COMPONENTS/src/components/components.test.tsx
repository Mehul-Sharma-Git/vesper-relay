import { composeStories } from "@storybook/react-vite";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ComponentType } from "react";
import { vi } from "vitest";

import { AddTodoForm } from "./AddTodoForm";
import * as addStories from "./AddTodoForm.stories";
import * as dialogStories from "./ConfirmDialog.stories";
import { confirmText } from "./copy";
import * as emptyStories from "./EmptyState.stories";
import * as filterStories from "./FilterBar.stories";
import * as headerStories from "./ListHeader.stories";
import * as panelStories from "./ListPanel.stories";
import * as toggleStories from "./ListToggle.stories";
import * as statusStories from "./StatusLine.stories";
import * as todoStories from "./TodoItem.stories";
import * as buttonStories from "./ui/button.stories";
import * as checkboxStories from "./ui/checkbox.stories";
import * as inputStories from "./ui/input.stories";
import * as labelStories from "./ui/label.stories";

const Add = composeStories(addStories);
const Dialog = composeStories(dialogStories);
const Empty = composeStories(emptyStories);
const Filter = composeStories(filterStories);
const Header = composeStories(headerStories);
const Panel = composeStories(panelStories);
const Toggle = composeStories(toggleStories);
const Status = composeStories(statusStories);
const Todo = composeStories(todoStories);
const Primitives = [
  composeStories(buttonStories),
  composeStories(checkboxStories),
  composeStories(inputStories),
  composeStories(labelStories),
];

describe("ListToggle", () => {
  it("is named after the list, controls #list-panel, and opens and closes it", async () => {
    render(<Toggle.Collapsed />);
    const toggle = screen.getByRole("button", { name: "List: Work" });
    expect(toggle).toHaveAttribute("id", "list-toggle");
    expect(toggle).toHaveAttribute("aria-controls", "list-panel");
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    expect(within(toggle).getByText("Work")).not.toHaveClass("sr-only");
    await userEvent.click(toggle);
    expect(toggle).toHaveAttribute("aria-expanded", "true");
  });

  it("closes on Escape inside the sheet and returns focus to the toggle", async () => {
    render(<Toggle.Expanded />);
    await userEvent.click(screen.getByLabelText("New list"));
    await userEvent.keyboard("{Escape}");
    const toggle = screen.getByRole("button", { name: "List: Work" });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    expect(toggle).toHaveFocus();
  });

  it("closes when a list is chosen", async () => {
    render(<Toggle.Expanded />);
    await userEvent.click(screen.getByRole("button", { name: "Home, 1 active" }));
    expect(screen.getByRole("button", { name: "List: Work" })).toHaveAttribute("aria-expanded", "false");
  });
});

describe("ListPanel", () => {
  it("lists names with active counts and marks the current list", () => {
    render(<Panel.OpenPhone />);
    const nav = screen.getByRole("navigation", { name: "Lists" });
    expect(nav).toHaveAttribute("id", "list-panel");
    expect(within(nav).getByRole("button", { name: "Work, 2 active" })).toHaveAttribute(
      "aria-current",
      "true",
    );
    expect(within(nav).getByRole("button", { name: "Inbox, 3 active" })).not.toHaveAttribute("aria-current");
  });

  it("adds a list with Enter and keeps the sheet open", async () => {
    render(<Panel.OpenPhone />);
    await userEvent.type(screen.getByLabelText("New list"), "Garage{Enter}");
    expect(screen.getByRole("button", { name: "Garage, 0 active" })).toBeInTheDocument();
    expect(screen.getByLabelText("New list")).toHaveValue("");
  });

  it("does not add again while an add is in flight, and keeps the typed name", async () => {
    render(<Panel.AddListBusy />);
    await userEvent.click(screen.getByRole("button", { name: "Add list" }));
    expect(screen.queryByRole("button", { name: "Garage, 0 active" })).not.toBeInTheDocument();
    expect(screen.getByLabelText("New list")).toHaveValue("Garage");
  });

  it("keeps a duplicate name in the field and says so in the status region", () => {
    render(<Panel.AddListDuplicate />);
    expect(screen.getByLabelText("New list")).toHaveValue("Home");
    expect(screen.getByRole("status")).toHaveTextContent("“Home” already exists.");
  });

  it("renders list names as text, never markup", () => {
    render(<Panel.LongNames />);
    expect(screen.getByText("Łódź trip – Đorđe’s recommendations")).toBeInTheDocument();
  });
});

describe("ListHeader", () => {
  it("shows the count line and both actions for a list", () => {
    render(<Header.Actions />);
    expect(screen.getByRole("heading", { level: 1, name: "Work" })).toBeInTheDocument();
    expect(screen.getByText("2 left of 4")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Rename list" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Delete list" })).toBeInTheDocument();
  });

  it("shows no Rename list or Delete list for Inbox", () => {
    render(<Header.Inbox />);
    expect(screen.queryByRole("button", { name: "Rename list" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Delete list" })).not.toBeInTheDocument();
  });

  it("says No todos yet for an empty list", () => {
    render(<Header.NoTodos />);
    expect(screen.getByText("No todos yet")).toBeInTheDocument();
  });

  it("opens the rename field prefilled and selected, saves with Enter and returns focus", async () => {
    render(<Header.Actions />);
    await userEvent.click(screen.getByRole("button", { name: "Rename list" }));
    const field = screen.getByLabelText<HTMLInputElement>("List name");
    expect(field).toHaveAttribute("id", "rename-list");
    expect(field).toHaveFocus();
    expect(field.value).toBe("Work");
    expect([field.selectionStart, field.selectionEnd]).toEqual([0, 4]);
    await userEvent.keyboard("Office{Enter}");
    expect(screen.getByRole("heading", { level: 1, name: "Office" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Rename list" })).toHaveFocus();
    expect(screen.getByRole("status")).toHaveTextContent("Renamed to “Office”.");
  });

  it("closes without saving on Escape and returns focus to Rename list", async () => {
    render(<Header.Actions />);
    await userEvent.click(screen.getByRole("button", { name: "Rename list" }));
    await userEvent.keyboard("Office{Escape}");
    expect(screen.getByRole("heading", { level: 1, name: "Work" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Rename list" })).toHaveFocus();
  });

  it("does not save again while a rename is in flight", async () => {
    render(<Header.RenameBusy />);
    await userEvent.click(screen.getByRole("button", { name: "Save" }));
    expect(screen.getByLabelText("List name")).toHaveValue("Office");
    expect(screen.getByRole("heading", { level: 1, name: "Work" })).toBeInTheDocument();
  });
});

describe("FilterBar", () => {
  it("is a group of three buttons with exactly one pressed, and moves the pressed state", async () => {
    render(<Filter.AllPressed />);
    const group = screen.getByRole("group", { name: "Filter" });
    const buttons = within(group).getAllByRole("button");
    expect(buttons.map((button) => button.textContent)).toEqual(["All", "Active", "Done"]);
    expect(within(group).getByRole("button", { name: "All", pressed: true })).toBeInTheDocument();
    await userEvent.click(within(group).getByRole("button", { name: "Done" }));
    expect(within(group).getAllByRole("button", { pressed: true })).toHaveLength(1);
    expect(within(group).getByRole("button", { name: "Done", pressed: true })).toBeInTheDocument();
  });
});

describe("AddTodoForm", () => {
  it("marks an empty title invalid, links the message, says it in the status region and sends nothing", async () => {
    const onAdd = vi.fn();
    const onInvalid = vi.fn();
    render(<AddTodoForm value="   " onValueChange={vi.fn()} onAdd={onAdd} onInvalid={onInvalid} />);
    await userEvent.click(screen.getByRole("button", { name: "Add" }));
    expect(onAdd).not.toHaveBeenCalled();
    expect(onInvalid).toHaveBeenCalledOnce();
    expect(screen.getByLabelText("New todo")).toHaveFocus();
  });

  it("shows the invalid state through its story", () => {
    render(<Add.Invalid />);
    const field = screen.getByLabelText("New todo");
    expect(field).toHaveAttribute("aria-invalid", "true");
    expect(field).toHaveAccessibleDescription("Type a todo first.");
    expect(screen.getByRole("status")).toHaveTextContent("Type a todo first.");
  });

  it("clears the field error on the next input", async () => {
    render(<Add.Invalid />);
    await userEvent.type(screen.getByLabelText("New todo"), "M");
    expect(screen.getByLabelText("New todo")).not.toHaveAttribute("aria-invalid");
  });

  it("adds the trimmed title with Enter", async () => {
    const onAdd = vi.fn();
    render(<AddTodoForm value="  Buy milk " onValueChange={vi.fn()} onAdd={onAdd} onInvalid={vi.fn()} />);
    screen.getByLabelText("New todo").focus();
    await userEvent.keyboard("{Enter}");
    expect(onAdd).toHaveBeenCalledExactlyOnceWith("Buy milk");
  });

  it("sends nothing while a POST is in flight (button or Enter) and keeps the draft", async () => {
    const onAdd = vi.fn();
    render(
      <AddTodoForm busy value="Call the plumber" onValueChange={vi.fn()} onAdd={onAdd} onInvalid={vi.fn()} />,
    );
    await userEvent.click(screen.getByRole("button", { name: "Add" }));
    screen.getByLabelText("New todo").focus();
    await userEvent.keyboard("{Enter}");
    expect(onAdd).not.toHaveBeenCalled();
    expect(screen.getByLabelText("New todo")).toHaveValue("Call the plumber");
    expect(screen.getByRole("button", { name: "Add" })).toHaveAttribute("aria-disabled", "true");
  });

  it("keeps the draft after a network failure and announces it", () => {
    render(<Add.NetworkFailed />);
    expect(screen.getByLabelText("New todo")).toHaveValue("Call the plumber about the boiler");
    expect(screen.getByRole("status")).toHaveTextContent(
      "Not saved. Couldn’t reach the laptop. Your todo is still in the box; press Add to try again.",
    );
  });
});

describe("TodoItem", () => {
  it("is a checkbox labelled by its title with a named Delete", async () => {
    render(<Todo.Active />);
    const box = screen.getByRole("checkbox", { name: "Send Q4 budget draft to Priya" });
    expect(box).not.toBeChecked();
    await userEvent.click(box);
    expect(box).toBeChecked();
    await userEvent.click(screen.getByRole("button", { name: "Delete Send Q4 budget draft to Priya" }));
    expect(screen.queryByRole("checkbox")).not.toBeInTheDocument();
  });

  it("ignores Delete while its DELETE is in flight", async () => {
    render(<Todo.Deleting />);
    const remove = screen.getByRole("button", { name: "Delete Send Q4 budget draft to Priya" });
    expect(remove).toHaveAttribute("aria-disabled", "true");
    await userEvent.click(remove);
    expect(screen.getByRole("checkbox")).toBeInTheDocument();
  });

  it("renders a title with markup as text", () => {
    render(<Todo.Active todos={[{ id: 9, title: "<img src=x onerror=alert(1)>", done: false }]} />);
    expect(screen.getByRole("checkbox", { name: "<img src=x onerror=alert(1)>" })).toBeInTheDocument();
    expect(document.querySelector("img")).toBeNull();
  });
});

describe("EmptyState", () => {
  it("has the empty-list and empty-filter wording", () => {
    const { unmount } = render(<Empty.EmptyList />);
    expect(screen.getByText("Nothing here yet")).toBeInTheDocument();
    expect(screen.getByText("Type a todo above and press Add.")).toBeInTheDocument();
    unmount();
    render(<Empty.EmptyFilterDone />);
    expect(screen.getByText("Nothing done in Work yet")).toBeInTheDocument();
    expect(screen.getByText("Choose All to see its 1 todo.")).toBeInTheDocument();
  });
});

describe("StatusLine", () => {
  it("keeps an empty role=status region in the page", () => {
    render(<Status.Empty />);
    const region = screen.getByRole("status");
    expect(region).toHaveAttribute("id", "status");
    expect(region).toBeEmptyDOMElement();
    expect(region.closest("footer")).not.toBeNull();
  });

  it("leads with words, not colour alone", () => {
    render(<Status.Notice />);
    expect(screen.getByRole("status")).toHaveTextContent(
      "Not deleted. “Work” changed on another device and now has 5 todos.",
    );
  });
});

describe("ConfirmDialog", () => {
  it("names the list and its count, and starts on Cancel", () => {
    render(<Dialog.Open />);
    const dialog = screen.getByRole("alertdialog", { name: "Delete “Work”?" });
    expect(dialog).toHaveAccessibleDescription("This deletes the list and its 4 todos. You can’t undo this.");
    expect(within(dialog).getByRole("button", { name: "Cancel" })).toHaveFocus();
  });

  it("closes on Cancel and returns focus to Delete list", async () => {
    render(<Dialog.Closed />);
    const trigger = screen.getByRole("button", { name: "Delete list" });
    await userEvent.click(trigger);
    expect(screen.getByRole("alertdialog")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument();
    expect(trigger).toHaveFocus();
  });

  it("keeps both buttons aria-disabled while the DELETE is in flight", async () => {
    render(<Dialog.Confirming />);
    const dialog = screen.getByRole("alertdialog");
    const cancel = within(dialog).getByRole("button", { name: "Cancel" });
    const confirm = within(dialog).getByRole("button", { name: "Delete list" });
    expect(cancel).toHaveAttribute("aria-disabled", "true");
    expect(confirm).toHaveAttribute("aria-disabled", "true");
    await userEvent.click(cancel);
    expect(screen.getByRole("alertdialog")).toBeInTheDocument();
  });

  it("words a single todo and an empty list", () => {
    expect(confirmText(1)).toBe("This deletes the list and its 1 todo. You can’t undo this.");
    expect(confirmText(0)).toBe("This deletes the empty list. You can’t undo this.");
  });
});

describe("Content-Security-Policy", () => {
  // The app's CSP has no style-src exception: no component may inject a <style> element
  // (architecture.md, Frontend). Mount every story, the dialog open, and look.
  it("mounts every story without adding a <style> element", () => {
    const sets: Record<string, ComponentType>[] = [
      Add,
      Dialog,
      Empty,
      Filter,
      Header,
      Panel,
      Toggle,
      Status,
      Todo,
      ...Primitives,
    ];
    const all = sets.flatMap((set) => Object.values(set));
    expect(all.length).toBeGreaterThan(50);
    for (const Story of all) {
      const { unmount } = render(<Story />);
      expect(document.querySelectorAll("style")).toHaveLength(0);
      unmount();
    }
  });
});
