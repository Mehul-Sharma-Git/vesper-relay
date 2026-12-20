import { CircleAlert } from "lucide-react";
import { type RefObject, type SyntheticEvent, useRef } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { cn } from "@/lib/utils";

export type AddTodoFormProps = {
  /** The draft in #new-todo; the page owns it so it survives a failed or refused request. */
  value: string;
  onValueChange: (value: string) => void;
  /** Called with the trimmed title when it is not empty and no Add is in flight. */
  onAdd: (title: string) => void;
  /** Called instead of onAdd when the title is empty or whitespace; nothing is sent. */
  onInvalid: () => void;
  /** The inline field error ("Type a todo first."); set by the page after onInvalid. */
  error?: string | null | undefined;
  /** A POST is in flight: Add is aria-disabled, a second submit does nothing, the value stays. */
  busy?: boolean;
  /** The #new-todo field, for the page to focus (after a 404, say). */
  inputRef?: RefObject<HTMLInputElement | null>;
  className?: string;
};

/** Label + Input#new-todo + Add + inline FieldError (components.json, AddTodoForm). Enter submits. */
export function AddTodoForm({
  value,
  onValueChange,
  onAdd,
  onInvalid,
  error,
  busy = false,
  inputRef,
  className,
}: AddTodoFormProps) {
  const ownRef = useRef<HTMLInputElement | null>(null);
  const field = inputRef ?? ownRef;
  const submit = (event: SyntheticEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (busy) return;
    const title = value.trim();
    if (!title) {
      onInvalid();
      field.current?.focus();
      return;
    }
    onAdd(title);
  };
  return (
    <form data-region="add-todo" noValidate onSubmit={submit} className={cn("mt-md", className)}>
      <Label htmlFor="new-todo">New todo</Label>
      <div className="flex gap-xs">
        <Input
          ref={field}
          id="new-todo"
          name="new-todo"
          maxLength={200}
          autoComplete="off"
          enterKeyHint="done"
          value={value}
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? "new-todo-error" : undefined}
          onChange={(event) => {
            onValueChange(event.target.value);
          }}
          className="flex-1"
        />
        <Button type="submit" variant="primary" busy={busy}>
          Add
        </Button>
      </div>
      {error ? (
        <p
          id="new-todo-error"
          className="mt-xs flex items-start gap-xs text-meta font-medium text-destructive"
        >
          <CircleAlert aria-hidden="true" className="mt-[0.0625rem] size-[1.125rem] shrink-0" />
          <span>{error}</span>
        </p>
      ) : null}
    </form>
  );
}
