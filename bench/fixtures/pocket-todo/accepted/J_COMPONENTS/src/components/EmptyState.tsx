import { Empty, EmptyDescription, EmptyHeader, EmptyTitle } from "@/components/ui/empty";

export type EmptyStateProps =
  | { variant: "empty-list" }
  | {
      variant: "empty-filter";
      /** The filter that came back empty. */
      filter: "active" | "done";
      /** The current list's name. */
      list: string;
      /** The list's whole todo count (All shows them). */
      total: number;
    };

const todos = (count: number) => `${String(count)} ${count === 1 ? "todo" : "todos"}`;

/** What replaces the todos <ul> when it has no rows (components.json, EmptyState). */
export function EmptyState(props: EmptyStateProps) {
  let title: string;
  let description: string;
  if (props.variant === "empty-list") {
    title = "Nothing here yet";
    description = "Type a todo above and press Add.";
  } else {
    title =
      props.filter === "active" ? `Nothing left to do in ${props.list}` : `Nothing done in ${props.list} yet`;
    description = `Choose All to see its ${todos(props.total)}.`;
  }
  return (
    <Empty data-region="empty-state" className="mt-md">
      <EmptyHeader>
        <EmptyTitle className="[overflow-wrap:anywhere]">{title}</EmptyTitle>
        <EmptyDescription>{description}</EmptyDescription>
      </EmptyHeader>
    </Empty>
  );
}
