"""Builds plan/design/screens/*.html, the Notebook hi-fi mocks, from one template so every screen
shares the same ids, labels and data-region names (design.md's controls).

    python3 -I plan/design/tools/build_screens.py

The pages follow the app's CSP (default-src 'self'): styles come from notebook.css, the one
script (mock.js) only opens the dialog and places focus for the screenshot, and nothing is
requested from another origin. Content is escaped with html.escape: names and titles are text.
"""
from html import escape
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "screens"

ICON = {
    "chevron": '<path d="m6 9 6 6 6-6"/>',
    "check": '<path d="M20 6 9 17l-5-5"/>',
    "saved": '<circle cx="12" cy="12" r="10"/><path d="m16 9-5.5 5.5L8 12"/>',
    "alert": '<circle cx="12" cy="12" r="10"/><line x1="12" x2="12" y1="8" y2="12"/><line x1="12" x2="12.01" y1="16" y2="16"/>',
    "device": '<path d="M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8"/><path d="M21 3v5h-5"/><path d="M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16"/><path d="M8 16H3v5"/>',
}


def icon(name):
    return f'<svg class="icon" viewBox="0 0 24 24" aria-hidden="true" focusable="false">{ICON[name]}</svg>'


# Lists come back from the API as Inbox first, then by case-folded name (api-contract.md).
LISTS = [("Inbox", 3), ("Birthday party for Nana: food and gifts", 5), ("Home", 1), ("Work", 2)]
WORK = [
    ("Send Q4 budget draft to Priya", False),
    ("Book room for Thursday retro", True),
    ("Review Amara's pull request on the export screen, then reply with two questions about the date format", False),
    ("Renew laptop charger order", True),
]
SAVED = ("saved", "Saved “Send Q4 budget draft to Priya”.")


def plural(n, word):
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


def list_panel(lists, current, new_list_value=""):
    items = []
    for i, (name, count) in enumerate(lists):
        cur = ' aria-current="true"' if name == current else ""
        items.append(
            f'<li><button type="button" class="list-item"{cur} data-region="list-item-{i + 1}">'
            f'<span class="list-name">{escape(name)}</span>'
            f'<span class="list-count"><span class="sr-only">, </span>{count}<span class="sr-only"> active</span></span>'
            f"</button></li>")
    value = f' value="{escape(new_list_value)}"' if new_list_value else ""
    return (
        '<nav id="list-panel" class="list-panel" aria-label="Lists" data-region="list-panel">'
        '<p class="eyebrow panel-brand" data-region="panel-brand">Pocket Todo</p>'
        '<h2 class="eyebrow panel-title" data-region="panel-title">Lists</h2>'
        f'<ul class="lists" data-region="lists">{"".join(items)}</ul>'
        '<form class="new-list" data-region="new-list" action="#">'
        '<label class="field-label" for="new-list">New list</label>'
        f'<div class="field-row"><input class="input" id="new-list" name="new-list" maxlength="40" autocomplete="off"{value}>'
        '<button type="submit" class="btn btn-secondary" data-region="add-list">Add list</button></div>'
        "</form></nav>")


def masthead(current, open_):
    return (
        '<header class="masthead" data-region="masthead"><p class="eyebrow">Pocket Todo</p>'
        f'<button type="button" id="list-toggle" class="list-toggle" aria-expanded="{"true" if open_ else "false"}" '
        'aria-controls="list-panel" data-region="list-toggle">'
        f'<span class="sr-only">List: </span><span class="name">{escape(current)}</span>{icon("chevron")}</button>'
        "</header>")


def list_head(current, todos, rename=False):
    left = sum(1 for _, done in todos if not done)
    meta = f"{left} left of {len(todos)}" if todos else "No todos yet"
    if current == "Inbox":
        actions = ""  # design.md: Inbox shows no Rename list / Delete list
    elif rename:
        actions = (
            '<form class="rename" data-region="rename" action="#">'
            '<label class="field-label" for="rename-list">List name</label>'
            f'<div class="field-row"><input class="input" id="rename-list" name="rename-list" maxlength="40" autocomplete="off" '
            f'value="{escape(current)}" data-mock-focus="select">'
            '<button type="submit" class="btn btn-primary" data-region="rename-save">Save</button>'
            '<button type="button" class="btn btn-secondary" data-region="rename-cancel">Cancel</button></div></form>')
    else:
        actions = (
            '<div class="list-actions" data-region="list-actions">'
            '<button type="button" class="btn btn-quiet" data-region="rename-list-button">Rename list</button>'
            '<button type="button" class="btn btn-quiet btn-quiet-danger" data-region="delete-list-button">Delete list</button></div>')
    return (
        '<header class="list-head" data-region="list-head">'
        f'<h1 class="list-title sr-only-phone" data-region="list-title">{escape(current)}</h1>'
        f'<p class="meta" data-region="list-meta">{meta}</p>{actions}</header>')


def filter_bar(pressed):
    btns = "".join(
        f'<button type="button" class="filter-btn" aria-pressed="{"true" if f == pressed else "false"}" '
        f'data-region="filter-{f.lower()}">{f}</button>' for f in ("All", "Active", "Done"))
    return f'<div class="filter" role="group" aria-label="Filter" data-region="filter">{btns}</div>'


def add_form(value="", invalid=False):
    attrs = ""
    if invalid:
        attrs = ' aria-invalid="true" aria-describedby="new-todo-error" data-mock-focus="focus"'
    val = f' value="{escape(value)}"' if value else ""
    err = (f'<p class="field-error" id="new-todo-error" data-region="new-todo-error">{icon("alert")}'
           "<span>Type a todo first.</span></p>") if invalid else ""
    return (
        '<form class="add" data-region="add-todo" action="#">'
        '<label class="field-label" for="new-todo">New todo</label>'
        f'<div class="field-row"><input class="input" id="new-todo" name="new-todo" maxlength="200" autocomplete="off"{val}{attrs}>'
        f'<button type="submit" class="btn btn-primary" data-region="add-button">Add</button></div>{err}</form>')


def todo_list(todos, empty=None):
    if not todos or empty:
        title, text = empty
        return (f'<div class="empty" data-region="empty-state"><p class="empty-title">{escape(title)}</p>'
                f'<p class="empty-text">{escape(text)}</p></div>')
    rows = []
    for i, (title, done) in enumerate(todos, 1):
        t = escape(title)
        state = "checked" if done else "unchecked"
        rows.append(
            f'<li class="todo{" is-done" if done else ""}" data-region="todo-{i}">'
            f'<button type="button" role="checkbox" aria-checked="{"true" if done else "false"}" data-state="{state}" '
            f'class="check" id="todo-{i}">{icon("check") if done else ""}</button>'
            f'<label class="todo-title" for="todo-{i}">{t}</label>'
            f'<button type="button" class="todo-delete" aria-label="Delete {t}">Delete</button></li>')
    return f'<ul class="todos" data-region="todos">{"".join(rows)}</ul>'


def status(tone_text):
    if not tone_text:
        return '<footer class="statusbar" data-region="statusbar"><p id="status" class="status" role="status"></p></footer>'
    tone, html = tone_text
    ic = {"saved": "saved", "notice": "device", "error": "alert"}[tone]
    body = html if tone != "saved" else escape(html)
    return (f'<footer class="statusbar" data-region="statusbar"><p id="status" class="status" role="status" '
            f'data-tone="{tone}" data-region="status">{icon(ic)}<span>{body}</span></p></footer>')


def dialog(name, total):
    what = "the empty list" if total == 0 else f"the list and its {plural(total, 'todo')}"
    return (
        '<dialog class="confirm" role="alertdialog" aria-labelledby="confirm-title" aria-describedby="confirm-text" '
        'data-region="confirm-dialog" data-mock-modal>'
        f'<h2 class="confirm-title" id="confirm-title">Delete “{escape(name)}”?</h2>'
        f'<p class="confirm-text" id="confirm-text">This deletes {what}. You can’t undo this.</p>'
        '<div class="confirm-actions">'
        '<button type="button" class="btn btn-secondary" autofocus data-region="confirm-cancel">Cancel</button>'
        '<button type="button" class="btn btn-primary" data-region="confirm-delete">Delete list</button></div></dialog>')


def page(slug, title, *, lists=LISTS, current="Work", todos=WORK, menu=False, filt="All", rename=False,
         add_value="", invalid=False, empty=None, stat=SAVED, confirm=None, note=""):
    script = '<script src="mock.js" defer></script>' if (confirm or invalid or rename) else ""
    body = (
        f'<div class="app{" is-menu-open" if menu else ""}" data-region="app">'
        + masthead(current, menu)
        + list_panel(lists, current)
        + '<main class="page" data-region="page">'
        + list_head(current, todos, rename)
        + filter_bar(filt)
        + add_form(add_value, invalid)
        + todo_list(todos if filt == "All" else [t for t in todos if t[1] == (filt == "Done")], empty)
        + "</main>"
        + status(stat)
        + "</div>"
        + (dialog(*confirm) if confirm else ""))
    html = (
        '<!doctype html>\n<html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        '<meta name="color-scheme" content="light dark">'
        f"<title>Pocket Todo · Notebook · {escape(title)}</title>"
        f'<meta name="description" content="{escape(note)}">'
        '<link rel="stylesheet" href="notebook.css">' + script + "</head>\n<body>" + body + "</body></html>\n")
    (OUT / f"{slug}.html").write_text(html, encoding="utf-8")
    return slug


WORK_AFTER_CONFLICT = WORK + [("Call the venue about Saturday's booking", False)]
LISTS_AFTER_CONFLICT = [("Inbox", 3), ("Birthday party for Nana: food and gifts", 5), ("Home", 1), ("Work", 3)]
LISTS_WITH_GARAGE = [("Inbox", 3), ("Birthday party for Nana: food and gifts", 5), ("Garage", 0), ("Home", 1), ("Work", 2)]
INBOX = [("Pick up dry cleaning", False), ("Call Mum back about Sunday", False), ("Buy stamps", False)]

SCREENS = [
    page("main", "Main screen", note="Work is current; filter All; four todos, two done, one long title; last save in the status line."),
    page("list-menu-open", "Phone list menu open", menu=True,
         note="Phone: #list-toggle expanded; #list-panel replaces the page; status line stays. From 720px identical to main (no toggle)."),
    page("delete-dialog", "Delete list confirmation", confirm=("Work", 4),
         note="Delete list pressed on Work (4 todos, rev noted when the dialog opened). Native <dialog> via showModal; focus on Cancel."),
    page("conflict-status", "Changed on another device", lists=LISTS_AFTER_CONFLICT, todos=WORK_AFTER_CONFLICT,
         stat=("notice", "<strong>Not deleted.</strong> “Work” changed on another device and now has 5 todos."),
         note="After a 409 on Delete list: Work stays current, lists and todos reloaded (5 todos), notice in the status line."),
    page("empty-list", "Empty list", lists=LISTS_WITH_GARAGE, current="Garage", todos=[],
         empty=("Nothing here yet", "Type a todo above and press Add."),
         stat=("saved", "Added list “Garage”."),
         note="Garage, a new list with no todos."),
    page("empty-filter", "Empty filter result", current="Inbox", todos=INBOX, filt="Done",
         empty=("Nothing done in Inbox yet", "Choose All to see its 3 todos."), stat=None,
         note="Inbox (no Rename list / Delete list) under the Done filter, with no done todos; status line empty."),
    page("validation-error", "Validation error", invalid=True,
         stat=("error", "Type a todo first."),
         note="Add pressed with an empty New todo: nothing sent, field marked invalid and focused, message beside it and in the status line."),
    page("rename-open", "Rename field open", rename=True,
         note="Rename list pressed: #rename-list replaces the actions, prefilled and selected; Enter or Save saves, Escape or Cancel closes."),
    page("network-error", "Network failure", add_value="Call the plumber about the boiler",
         stat=("error", "<strong>Not saved.</strong> Couldn’t reach the laptop. Your todo is still in the box; press Add to try again."),
         note="Add failed (network): draft kept in #new-todo, one POST only, message in the status line. Extra state from design.md."),
]

if __name__ == "__main__":
    print("\n".join(SCREENS))
