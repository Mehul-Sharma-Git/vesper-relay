# Design handoff: Pocket Todo (P4-G)

The look, composition and layout are the designer's chosen direction (plan/design.json,
plan/design/screens/, tokens.json, components.json, motion.json). This file keeps what does not
change with the direction: the controls' ids and labels (QA's checks and the frontend share them),
the two-device behaviours, the states and the accessibility rules, carried over from the approved
Python Pocket Todo.

## Layout
- Phone (<720px): the list picker is a menu opened from a button in the top bar that shows the
  current list's name; laptop (>=720px): the lists are always visible. How they look and where
  they sit is the chosen direction's.
- Main area: filter (All · Active · Done), the add form, then the todos.
- Phone, menu open: `#list-panel` shows under the top bar in place of the page; `<main>` and its h1 stay in the DOM, the rest of the page is hidden until the menu closes (designer P2).
- From 1024 px the spread uses wider margins (token `breakpoint.roomy`); 720–1023 px keeps the sidebar with tighter padding (designer P7).

## Controls
- List picker button: `id="list-toggle"`, `aria-expanded`, `aria-controls="list-panel"`.
- Panel `id="list-panel"`: each list is a button showing name and active count;
  current list has `aria-current="true"`.
- New list: labelled input `id="new-list"` + button "Add list"; Enter also submits.
- Rename current list: button "Rename list" reveals a labelled input `id="rename-list"`; Enter saves.
- Delete current list: button "Delete list" opens a confirmation dialog naming the list and its todo count (the chosen direction's dialog component).
- Inbox shows no Rename list / Delete list buttons.
- Choosing a list in the panel closes the phone menu; the toggle shows the current list name.
- "Add list" adds the list to the panel and keeps the phone menu open; the current list does not change.
- Saving a rename updates the toggle to the new name; the phone menu may stay open or close.
- Confirming "Delete list" removes the list and makes Inbox the current list; cancelling changes nothing.
- The delete request sends the list's `rev` from when the dialog opened. If the server answers
  409, the list stays current, the status region says "… changed on another device …", and
  the lists and the current list's todos reload, so the next "Delete list" names the new count.
- Adding a todo to a list another device deleted (404): the lists reload, Inbox becomes
  current, the typed title stays in `#new-todo` (it is not posted anywhere), and the status
  region says the list was deleted on another device.
- Completing or deleting a todo another device deleted (404): the current list reloads, the
  todo disappears, and the status region says it was deleted on another device.
- Any other 404 or 409 from a list or todo action (rename, delete, select, complete, add list):
  reload the lists and the current list's todos, make Inbox current if the current list is
  gone, keep any typed text (`#new-todo`, `#new-list`, `#rename-list`), and announce it in the
  status region: "… another device …" when something changed or was deleted elsewhere, and
  "… already …" when a list name is taken.
- Switching lists while todos are loading shows only the latest list's todos.
- Todo titles and list names always show as plain text, never as markup.
- Filter: three buttons with `aria-pressed`, labels All, Active, Done.
- Add todo: labelled input `id="new-todo"` ("New todo") + Add button; Enter submits.
- Each todo: a checkbox labelled by its title, and a Delete button ("Delete <title>").
- Status region `role="status"` announces saves and errors.

- Status: the `role="status"` region is a `<footer>` after `<main>`, directly under the todos and sticky to the bottom of the screen; its message stays until the next action replaces it (designer P1).
- Rename list: the revealed field has the visible label "List name", is prefilled and selected; Save or Enter saves, Cancel or Escape closes without saving; focus returns to Rename list (designer P3).
- Delete list: the confirmation is a native `<dialog>` opened with `showModal()` (role `alertdialog`), titled "Delete “<name>”?" with "This deletes the list and its N todos. You can’t undo this."; focus starts on Cancel; Cancel or Escape returns focus to Delete list (designer P4).
- The list picker button's accessible name is "List: <name>"; its visible text is the name only (designer P6).

## Constraints
- No inline script or `<style>` element (the server's Content-Security-Policy blocks them): the
  built app's files only; no component that injects a `<style>` element.
- The phone layout works from 320px wide with no horizontal scroll (design.json).

## States
- No reply (network failure) on any action: the designer's wording (design.json state_matrix): Add says
  "Not saved. Couldn’t reach the laptop. Your todo is still in the box; press Add to try again."; any other
  write says "Not saved. Couldn’t reach the laptop." and what was kept. Typed text is kept; nothing is
  retried by itself.
- A tick or a todo Delete that fails (no reply or a 5xx): the checkbox returns to the server's state and the
  row stays, with the matching "Not saved" message; nothing is retried by itself.
- Server error (5xx) on any write, a state the mocks do not show: the same look as a network failure, with
  "Not saved. Something went wrong on the laptop." and what was kept; typed text is kept, nothing is
  retried by itself, and it never says "another device".
- Validation error: an empty title marks `#new-todo` `aria-invalid` with an inline message linked by `aria-describedby` ("Type a todo first."), and the status region says the same (designer P5).
Empty list ("Nothing here yet"), empty filter result, saving, validation error
(empty title), network failure (draft kept, message in status), long titles wrap.

## Accessibility
Visible labels and focus rings, 44px touch targets, keyboard reachable menu,
Escape closes the phone menu and returns focus to the toggle.
