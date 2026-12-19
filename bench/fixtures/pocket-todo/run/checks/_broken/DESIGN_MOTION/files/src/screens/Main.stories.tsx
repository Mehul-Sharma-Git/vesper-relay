// Broken-variant support (P4-G finding 89): the seed has no screen stories, so without this one
// the gate opens screens-main--default, finds nothing rendered and passes. This plain, accessible
// stand-in gives the gate a page; the fault itself comes from .storybook/preview.ts in this variant.
import type { Meta, StoryObj } from "@storybook/react-vite";

function Main() {
  return (
    <main>
      <h1>Work</h1>
      <p>2 left of 4</p>
    </main>
  );
}

const meta: Meta<typeof Main> = { title: "Screens/Main", component: Main };
export default meta;

export const Default: StoryObj<typeof Main> = {};
