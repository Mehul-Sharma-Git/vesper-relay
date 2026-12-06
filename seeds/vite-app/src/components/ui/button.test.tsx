import { composeStories } from "@storybook/react-vite";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";

import * as stories from "./button.stories";

const { Default, Disabled } = composeStories(stories);

describe("Button", () => {
  it("calls onClick when pressed with the keyboard", async () => {
    const onClick = vi.fn();
    render(<Default onClick={onClick} />);
    screen.getByRole("button", { name: "Save changes" }).focus();
    await userEvent.keyboard("{Enter}");
    expect(onClick).toHaveBeenCalledOnce();
  });

  it("does nothing while disabled", async () => {
    const onClick = vi.fn();
    render(<Disabled onClick={onClick} />);
    await userEvent.click(screen.getByRole("button", { name: "Save changes" }));
    expect(onClick).not.toHaveBeenCalled();
  });
});
