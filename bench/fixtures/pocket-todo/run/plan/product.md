# Product: Pocket Todo

## User and journey
One person (the owner) keeps personal todos. On the laptop or on the phone over
home Wi-Fi, they open the app, pick a list (Inbox, Work, Home…), type a todo and
press Add. Later they tick it done, filter to Active to see what is left, or
delete it. They create, rename and delete their own lists.

## Scope
- Lists: Inbox always exists. Create, rename, delete other lists. Deleting a list
  deletes its todos after the user confirms, and only if the list has not changed since.
- Two devices at once: no todo or list is lost or undone without notice. Deleting a list that
  changed on another device is refused; acting on something another device deleted says so.
  Renames and ticking a todo done or not done are last write wins (architecture.md, C5).
- Other websites open in the same browser cannot read, change or frame the todos.
- Todos: title + done state, in exactly one list. Add, mark done/not done, delete.
- Filter the current list by All / Active / Done.
- Data persists in SQLite on the laptop and survives a restart.

## Excluded
Accounts/login, hosting, offline mode, due dates, tags, reordering, sharing.

## Delivery target
One Go program (standard library HTTP server) that stores the data in SQLite on the laptop
and serves the built React app (Vite) and its JSON API from the same origin, exported to a new
folder. Run from the folder: `pnpm build`, then `go -C server run ./cmd/pocket-todo --db
~/pocket-todo.sqlite3 [--addr 0.0.0.0:8742]` (or the built binary), then open
`http://localhost:8742` on the laptop or `http://<laptop IP>:8742` on the phone. Run one server per database file. The export carries a GitHub Actions CI file that runs
the same commands as the plan's gates.

## Carried over
The product decisions above are the owner's from the 9 Nov 2026 Pocket Todo run and the P1-G to
P3-G gates (`docs/plan/fixtures/pocket-todo/`). What is new for the P4-G gate: the stack (a Go API
and a React app, the owner's answers in the recommended set) and a fresh design from the designer.
