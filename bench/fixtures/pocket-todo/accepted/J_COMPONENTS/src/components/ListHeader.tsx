import { type Ref, type SyntheticEvent, useEffect, useRef } from "react";

import { countLine } from "@/components/copy";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

export type ListHeaderProps = {
  /** The current list's name (the h1). */
  name: string;
  /** Inbox has no Rename list or Delete list. */
  inbox: boolean;
  /** Counts for the whole list, never the filtered rows. */
  active: number;
  total: number;
  /** The rename form replaces the actions while open. */
  renameOpen?: boolean;
  /** The typed name in #rename-list; the page owns it so a refused rename keeps it. */
  renameValue?: string;
  onRenameValueChange?: (value: string) => void;
  onRenameStart?: () => void;
  /** Enter or Save: called with the typed name unless a rename is already in flight. */
  onRenameSave?: (name: string) => void;
  /** Escape or Cancel. */
  onRenameCancel?: () => void;
  /** The PATCH is in flight: Save is aria-disabled and a second submit does nothing. */
  renameBusy?: boolean;
  onDelete?: () => void;
  /** "Delete list" while its dialog is open and the DELETE is in flight. */
  deleteBusy?: boolean;
  /** The Delete list button, so the dialog can return focus to it. */
  deleteButtonRef?: Ref<HTMLButtonElement>;
  className?: string;
};

/**
 * The list headline (components.json, ListHeader): the h1 (visually hidden on the phone, where
 * #list-toggle is the headline), "N left of M", and Rename list / Delete list, or the rename form
 * in their place. Opening the form focuses and selects #rename-list; closing it, saved or not,
 * returns focus to Rename list.
 */
export function ListHeader({
  name,
  inbox,
  active,
  total,
  renameOpen = false,
  renameValue = "",
  onRenameValueChange,
  onRenameStart,
  onRenameSave,
  onRenameCancel,
  renameBusy = false,
  onDelete,
  deleteBusy = false,
  deleteButtonRef,
  className,
}: ListHeaderProps) {
  const renameButton = useRef<HTMLButtonElement>(null);
  const renameInput = useRef<HTMLInputElement>(null);
  const wasOpen = useRef(renameOpen);

  // Move focus with the form: into the field when it opens, back to Rename list when it closes.
  useEffect(() => {
    if (renameOpen && !wasOpen.current) {
      renameInput.current?.focus();
      renameInput.current?.select();
    } else if (!renameOpen && wasOpen.current) {
      renameButton.current?.focus();
    }
    wasOpen.current = renameOpen;
  }, [renameOpen]);

  const save = (event: SyntheticEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!renameBusy) onRenameSave?.(renameValue);
  };

  return (
    <header data-region="list-head" className={className}>
      <h1
        data-region="list-title"
        className="sr-only font-display text-display [overflow-wrap:anywhere] wide:not-sr-only"
      >
        {name}
      </h1>
      <p data-region="list-meta" className="mt-xs text-meta text-muted-foreground wide:mt-sm">
        {countLine(active, total)}
      </p>
      {inbox ? null : renameOpen ? (
        <form
          data-region="rename-form"
          noValidate
          onSubmit={save}
          onKeyDown={(event) => {
            if (event.key === "Escape") {
              event.preventDefault();
              event.stopPropagation();
              onRenameCancel?.();
            }
          }}
          className="mt-sm animate-fade-in"
        >
          <Label htmlFor="rename-list">List name</Label>
          <div className="flex flex-wrap gap-xs">
            <Input
              ref={renameInput}
              id="rename-list"
              name="rename-list"
              maxLength={40}
              autoComplete="off"
              value={renameValue}
              onChange={(event) => onRenameValueChange?.(event.target.value)}
              className="flex-[1_1_100%] wide:flex-[1_1_12rem]"
            />
            <Button type="submit" variant="primary" busy={renameBusy}>
              Save
            </Button>
            <Button variant="secondary" onClick={onRenameCancel}>
              Cancel
            </Button>
          </div>
        </form>
      ) : (
        <div data-region="list-actions" className="mt-2xs -ml-sm flex flex-wrap gap-2xs wide:mt-xs">
          <Button ref={renameButton} variant="quiet" onClick={onRenameStart}>
            Rename list
          </Button>
          <Button ref={deleteButtonRef} variant="quiet-danger" busy={deleteBusy} onClick={onDelete}>
            Delete list
          </Button>
        </div>
      )}
    </header>
  );
}
