import { composeStories } from "@storybook/react-vite";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import * as checkboxStories from "./checkbox.stories";
import * as inputStories from "./input.stories";
import * as labelStories from "./label.stories";

const { Unchecked, Busy: CheckboxBusy } = composeStories(checkboxStories);
const { Invalid, Filled } = composeStories(inputStories);
const { Default: LabelDefault } = composeStories(labelStories);

describe("Checkbox", () => {
  it("is labelled by its title and toggles from the title or Space", async () => {
    render(<Unchecked />);
    const box = screen.getByRole("checkbox", { name: "Send Q4 budget draft to Priya" });
    expect(box).not.toBeChecked();
    await userEvent.click(screen.getByText("Send Q4 budget draft to Priya"));
    expect(box).toBeChecked();
    box.focus();
    await userEvent.keyboard(" ");
    expect(box).not.toBeChecked();
  });

  it("keeps the tick and ignores clicks while its PATCH is in flight", async () => {
    render(<CheckboxBusy />);
    const box = screen.getByRole("checkbox");
    expect(box).toHaveAttribute("aria-disabled", "true");
    expect(box).toBeChecked();
    await userEvent.click(box);
    expect(box).toBeChecked();
  });
});

describe("Input and Label", () => {
  it("links the field error and marks the field invalid", () => {
    render(<Invalid />);
    const field = screen.getByLabelText("New todo");
    expect(field).toHaveAttribute("aria-invalid", "true");
    expect(field).toHaveAccessibleDescription("Type a todo first.");
  });

  it("keeps a value and a visible label", () => {
    render(<Filled />);
    expect(screen.getByLabelText("New todo")).toHaveValue("Call the plumber about the boiler");
  });

  it("labels its field", () => {
    render(<LabelDefault />);
    expect(screen.getByLabelText("New list")).toBeInTheDocument();
  });
});
