import { type MouseEvent, type RefObject, type SyntheticEvent, useEffect, useRef } from "react";

import { confirmText } from "@/components/copy";
import { Button } from "@/components/ui/button";

export type ConfirmDialogProps = {
  open: boolean;
  /** The list's name and todo count as captured when the dialog opened. */
  name: string;
  total: number;
  /** The DELETE is in flight: both buttons aria-disabled; Escape and the backdrop do nothing. */
  busy?: boolean;
  /** Cancel, Escape or a click on the backdrop: nothing is sent. */
  onCancel: () => void;
  onConfirm: () => void;
  /**
   * Where focus goes when the dialog closes: by default the element that had focus when it opened
   * ("Delete list"); after a 204 the page points it at #list-toggle or the Inbox list item.
   */
  returnFocusTo?: RefObject<HTMLElement | null> | undefined;
};

/**
 * The delete-list confirmation (components.json, ConfirmDialog): a native <dialog> opened with
 * showModal(), role alertdialog, focus starting on Cancel. No Radix overlay, so no <style>
 * element; the backdrop, scroll lock and animation are stylesheet rules (src/styles/index.css).
 */
export function ConfirmDialog({
  open,
  name,
  total,
  busy = false,
  onCancel,
  onConfirm,
  returnFocusTo,
}: ConfirmDialogProps) {
  const dialog = useRef<HTMLDialogElement>(null);
  const cancel = useRef<HTMLButtonElement>(null);
  const opener = useRef<HTMLElement | null>(null);

  useEffect(() => {
    const element = dialog.current;
    if (!element) return;
    if (open && !element.open) {
      opener.current = document.activeElement instanceof HTMLElement ? document.activeElement : null;
      element.showModal();
      cancel.current?.focus();
    } else if (!open && element.open) {
      element.close();
      (returnFocusTo?.current ?? opener.current)?.focus();
    }
  }, [open, returnFocusTo]);

  // Escape: the page decides (it closes the dialog by setting open to false).
  const onCancelEvent = (event: SyntheticEvent<HTMLDialogElement>) => {
    event.preventDefault();
    if (!busy) onCancel();
  };
  // The browser closed it anyway (a repeated Escape): keep it while busy, else treat as Cancel.
  const onCloseEvent = () => {
    const element = dialog.current;
    if (!open || !element) return;
    if (busy) element.showModal();
    else onCancel();
  };
  const onBackdrop = (event: MouseEvent<HTMLDialogElement>) => {
    const element = dialog.current;
    if (!element || event.target !== element || busy) return;
    const box = element.getBoundingClientRect();
    const inside =
      event.clientX >= box.left &&
      event.clientX <= box.right &&
      event.clientY >= box.top &&
      event.clientY <= box.bottom;
    if (!inside) onCancel();
  };

  return (
    <dialog
      ref={dialog}
      role="alertdialog"
      aria-labelledby="confirm-title"
      aria-describedby="confirm-text"
      data-region="confirm-dialog"
      onCancel={onCancelEvent}
      onClose={onCloseEvent}
      onClick={onBackdrop}
      className="confirm-dialog m-auto w-[calc(100%-2*var(--spacing-md))] max-w-dialog rounded-lg border border-input bg-popover p-lg text-popover-foreground shadow-dialog"
    >
      <h2 id="confirm-title" className="font-display text-title [overflow-wrap:anywhere]">
        Delete “{name}”?
      </h2>
      <p id="confirm-text" className="mt-xs text-body text-pretty">
        {confirmText(total)}
      </p>
      <div className="mt-lg flex flex-wrap justify-end gap-xs">
        <Button ref={cancel} variant="secondary" busy={busy} onClick={onCancel}>
          Cancel
        </Button>
        <Button variant="destructive" busy={busy} onClick={onConfirm}>
          Delete list
        </Button>
      </div>
    </dialog>
  );
}
