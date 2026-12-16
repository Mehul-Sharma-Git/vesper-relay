import type { Meta, StoryObj } from "@storybook/react-vite";
import { useState } from "react";

import { CakeEnquiry } from "./CakeEnquiry";
import { contact, flavours, focusFirst, sizes } from "./fixtures.stories";

export default {
  title: "Components/CakeEnquiry",
  component: CakeEnquiry,
  decorators: [(Story) => <div className="max-w-[40rem]">{Story()}</div>],
} satisfies Meta<typeof CakeEnquiry>;
type Story = StoryObj;

// The story stands in for J_PAGE's cake island: it builds the prefilled mailto: link.
function mailto(sizeValue: string, flavourValue: string) {
  const size = sizes.find((item) => item.value === sizeValue)?.label ?? "";
  const flavour = (flavours.find((item) => item.value === flavourValue)?.label ?? "").toLowerCase();
  const body = `Hello Crumb & Co.,\n\nI'd like to ask about a ${size} ${flavour} cake.\nDate wanted: \nMessage on the cake: \nMy phone number: \n\nThank you`;
  return `mailto:${contact.email}?subject=${encodeURIComponent(`Cake enquiry: ${size} ${flavour}`)}&body=${encodeURIComponent(body)}`;
}

function Island({ size: initialSize, flavour: initialFlavour }: { size: string; flavour: string }) {
  const [size, setSize] = useState(initialSize);
  const [flavour, setFlavour] = useState(initialFlavour);
  return (
    <CakeEnquiry
      sizes={sizes}
      flavours={flavours}
      size={size}
      flavour={flavour}
      onSizeChange={setSize}
      onFlavourChange={setFlavour}
      href={mailto(size, flavour)}
      hydrated
      contact={contact}
    />
  );
}

const ignore = () => {};

export const Default: Story = { render: () => <Island size="8" flavour="Lemon and elderflower" /> };
export const Hydrated: Story = { render: () => <Island size="8" flavour="Lemon and elderflower" /> };
export const NoJs: Story = {
  name: "No JS",
  render: () => (
    <CakeEnquiry
      sizes={sizes}
      flavours={flavours}
      size="8"
      flavour="Lemon and elderflower"
      onSizeChange={ignore}
      onFlavourChange={ignore}
      href={`mailto:${contact.email}`}
      hydrated={false}
      contact={contact}
    />
  ),
};
export const Changed: Story = {
  name: "Changed (10-inch, chocolate and salted caramel)",
  render: () => <Island size="10" flavour="Chocolate and salted caramel" />,
};
export const Focus: Story = {
  name: "Focus (on the changed radio)",
  render: () => <Island size="10" flavour="Chocolate and salted caramel" />,
  play: focusFirst("input[name='flavour']:checked"),
};
