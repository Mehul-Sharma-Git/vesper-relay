import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { cn } from "@/lib/utils";

export type TodoItemProps = {
  id: number;
  title: string;
  done: boolean;
  /** A request for this todo is in flight: its control is aria-disabled and ignores clicks. */
  busy?: "toggling" | "deleting" | undefined;
  onDoneChange: (done: boolean) => void;
  onDelete: () => void;
};

/**
 * One todo row (components.json, TodoItem): a round checkbox labelled by the title, the title as
 * plain text, and a Delete button named "Delete <title>". A row in a list, not a card.
 */
export function TodoItem({ id, title, done, busy, onDoneChange, onDelete }: TodoItemProps) {
  const checkboxId = `todo-${String(id)}`;
  return (
    <li
      data-region={checkboxId}
      aria-busy={busy ? true : undefined}
      className="grid grid-cols-[2.125rem_minmax(0,1fr)_auto] items-start border-b border-border"
    >
      <Checkbox
        id={checkboxId}
        checked={done}
        busy={busy === "toggling"}
        onCheckedChange={(checked) => {
          onDoneChange(checked === true);
        }}
      />
      <label
        htmlFor={checkboxId}
        className={cn(
          "min-h-target cursor-pointer py-[0.6875rem] text-todo [overflow-wrap:anywhere]",
          done && "text-muted-foreground line-through decoration-input",
        )}
      >
        {title}
      </label>
      <Button
        variant="row-delete"
        aria-label={`Delete ${title}`}
        busy={busy === "deleting"}
        onClick={onDelete}
      >
        Delete
      </Button>
    </li>
  );
}
