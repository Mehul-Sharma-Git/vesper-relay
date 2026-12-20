import type { KeyboardEvent, Ref, SyntheticEvent } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { cn } from "@/lib/utils";

export type ListSummary = { id: number; name: string; active: number };

export type ListPanelProps = {
  lists: readonly ListSummary[];
  currentId: number;
  /** Phone (<720px): the sheet is open. From 720px the panel always shows. */
  open: boolean;
  /** The lists request is pending: the previous lists stay, no spinner. */
  loading?: boolean;
  onSelect: (id: number) => void;
  /** Escape inside the open sheet: the page closes it and focuses #list-toggle. */
  onClose?: () => void;
  /** The typed name in #new-list; the page owns it so a refused add keeps it. */
  newListValue: string;
  onNewListValueChange: (value: string) => void;
  /** Enter or Add list, unless an add is already in flight. */
  onAddList: (name: string) => void;
  addBusy?: boolean;
  newListRef?: Ref<HTMLInputElement>;
  className?: string;
};

/**
 * The lists (components.json, ListPanel): <nav id=list-panel>, the laptop's sidebar from 720px and
 * the phone's sheet under the masthead when #list-toggle opens it. Each list is a button with its
 * name and active count; the current one has aria-current="true".
 */
export function ListPanel({
  lists,
  currentId,
  open,
  loading = false,
  onSelect,
  onClose,
  newListValue,
  onNewListValueChange,
  onAddList,
  addBusy = false,
  newListRef,
  className,
}: ListPanelProps) {
  const add = (event: SyntheticEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!addBusy) onAddList(newListValue);
  };
  const escape = (event: KeyboardEvent<HTMLElement>) => {
    if (event.key === "Escape" && open && onClose) {
      event.preventDefault();
      onClose();
    }
  };
  return (
    <nav
      id="list-panel"
      aria-label="Lists"
      data-region="list-panel"
      data-open={open || undefined}
      onKeyDown={escape}
      className={cn(
        open ? "block animate-sheet-in px-lg pt-lg pb-xl" : "hidden",
        "wide:sticky wide:top-0 wide:block wide:h-dvh wide:animate-none wide:overflow-auto wide:border-r wide:border-border",
        "wide:py-2xl wide:pr-lg wide:pl-xl roomy:pr-xl roomy:pl-3xl",
        className,
      )}
    >
      <p className="mb-lg hidden text-eyebrow text-muted-foreground uppercase wide:block">Pocket Todo</p>
      <h2 className="mb-xs text-eyebrow text-muted-foreground uppercase wide:sr-only">Lists</h2>
      <ul aria-busy={loading || undefined}>
        {lists.map((list) => {
          const current = list.id === currentId;
          return (
            <li key={list.id} className="border-t border-border first:border-t-0 wide:border-t-0">
              <button
                type="button"
                aria-current={current ? "true" : undefined}
                onClick={() => {
                  onSelect(list.id);
                }}
                className={cn(
                  "group flex min-h-target w-full cursor-pointer items-baseline justify-between gap-sm py-xs text-left wide:py-2xs",
                  "font-display text-index transition-colors duration-fast ease-move hover:text-foreground",
                  current ? "text-foreground" : "text-muted-foreground",
                )}
              >
                <span
                  className={cn(
                    "min-w-0 [overflow-wrap:anywhere] underline-offset-[0.375rem]",
                    current
                      ? "underline decoration-primary decoration-3"
                      : "group-hover:underline group-hover:decoration-input group-hover:decoration-1",
                  )}
                >
                  {list.name}
                </span>
                <span className="shrink-0 font-sans text-count text-muted-foreground tabular-nums">
                  <span className="sr-only">,</span> {list.active} <span className="sr-only">active</span>
                </span>
              </button>
            </li>
          );
        })}
      </ul>
      <form data-region="new-list" noValidate onSubmit={add} className="mt-xl">
        <Label htmlFor="new-list">New list</Label>
        <div className="flex flex-wrap gap-xs">
          <Input
            ref={newListRef}
            id="new-list"
            name="new-list"
            maxLength={40}
            autoComplete="off"
            value={newListValue}
            onChange={(event) => {
              onNewListValueChange(event.target.value);
            }}
            className="flex-[1_1_10rem]"
          />
          <Button type="submit" variant="secondary" busy={addBusy}>
            Add list
          </Button>
        </div>
      </form>
    </nav>
  );
}
