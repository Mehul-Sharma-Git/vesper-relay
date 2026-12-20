import { composeStories } from "@storybook/react-vite";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";

import * as stories from "./button.stories";

const { Default, Busy, Pressed, RowDelete } = composeStories(stories);

describe("Button", () => {
  it("calls onClick when pressed with the keyboard", async () => {
    const onClick = vi.fn();
    render(<Default onClick={onClick} />);
    screen.getByRole("button", { name: "Add" }).focus();
    await userEvent.keyboard("{Enter}");
    expect(onClick).toHaveBeenCalledOnce();
  });

  it("is aria-disabled, focusable and does nothing while busy", async () => {
    const onClick = vi.fn();
    render(<Busy onClick={onClick} />);
    const button = screen.getByRole("button", { name: "Add" });
    expect(button).toHaveAttribute("aria-disabled", "true");
    expect(button).not.toBeDisabled();
    await userEvent.click(button);
    button.focus();
    await userEvent.keyboard("{Enter}");
    expect(onClick).not.toHaveBeenCalled();
    expect(button).toHaveFocus();
  });

  it("does not submit its form while busy", async () => {
    const onSubmit = vi.fn();
    render(
      <form
        onSubmit={(event) => {
          event.preventDefault();
          onSubmit();
        }}
      >
        <Busy type="submit" />
      </form>,
    );
    await userEvent.click(screen.getByRole("button", { name: "Add" }));
    expect(onSubmit).not.toHaveBeenCalled();
  });

  it("exposes the filter's pressed state", () => {
    render(<Pressed />);
    expect(screen.getByRole("button", { name: "All", pressed: true })).toBeInTheDocument();
  });

  it("names a row's Delete after its todo", () => {
    render(<RowDelete />);
    expect(screen.getByRole("button", { name: "Delete Send Q4 budget draft to Priya" })).toHaveTextContent(
      "Delete",
    );
  });
});
