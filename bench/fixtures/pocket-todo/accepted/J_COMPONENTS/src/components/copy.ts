// The interface's wording and option lists (design.md, components.json), shared by the components,
// their stories and tests, and the pages.

export const EMPTY_TITLE_MESSAGE = "Type a todo first.";

export type Filter = "all" | "active" | "done";

export const FILTERS: readonly { value: Filter; label: string }[] = [
  { value: "all", label: "All" },
  { value: "active", label: "Active" },
  { value: "done", label: "Done" },
];

/** "2 left of 4", or "No todos yet": counts for the whole list, never the filtered rows. */
export function countLine(active: number, total: number) {
  return total === 0 ? "No todos yet" : `${String(active)} left of ${String(total)}`;
}

/** The delete dialog's text, from the todo count captured when it opened. */
export function confirmText(total: number) {
  const what =
    total === 0 ? "the empty list" : `the list and its ${String(total)} ${total === 1 ? "todo" : "todos"}`;
  return `This deletes ${what}. You can’t undo this.`;
}
