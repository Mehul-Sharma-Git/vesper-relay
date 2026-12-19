"""G_BROWSER: real Chromium at phone (320px), the 719/720px breakpoint and laptop (1280px) widths.
Usage: browser.py CANDIDATE_DIR. Requires Python Playwright with Chromium on the gate host.

The app is built from the candidate (`pnpm run build`; node_modules comes from build setup) and served
by the candidate's Go server (`--static dist`, as product.md runs it), so the page runs under the
server's real Content-Security-Policy. "Another device" is this script calling the API directly while
the page is open. Ids, labels, copy and focus rules are plan/design.md's; the states are
plan/design/screens/.

Rows of plan/acceptance.md checked here: R5, R7 and items A1, A6, C1, C2, C4, C7, C9 (P4-G rewrite of
the P1-G to P3-G gate for the Notebook design; P2-G's accepted findings kept)."""
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

for candidate in ("/opt/pw-browsers", "/opt/playwright", str(Path.home() / ".cache/ms-playwright")):
    if "PLAYWRIGHT_BROWSERS_PATH" not in os.environ and Path(candidate).is_dir():
        os.environ["PLAYWRIGHT_BROWSERS_PATH"] = candidate

sys.path.insert(0, str(Path(__file__).resolve().parent))
from api import call, server
from playwright.sync_api import expect, sync_playwright

expect.set_options(timeout=5000)
ANOTHER_DEVICE = re.compile("another device", re.I)
ALREADY = re.compile("already", re.I)
NOT_SAVED = re.compile(r"not saved|couldn.t reach", re.I)
EMPTY_TITLE = "Type a todo first."

# Before any page script: record every CSP violation, and every text the status region shows, so a
# step can prove a new announcement without touching the DOM React owns.
RECORD = """(() => {
  window.__csp = [];
  document.addEventListener('securitypolicyviolation',
    (e) => window.__csp.push(e.violatedDirective + ' ' + (e.blockedURI || 'inline') + ' ' + (e.sourceFile || '')));
  window.__status = [];
  new MutationObserver((records) => {
    const el = document.querySelector('[role=status]');
    if (!el) return;
    const touched = records.some((r) => el.contains(r.target) || r.target.contains(el));
    const text = el.textContent.replace(/\\s+/g, ' ').trim();
    if (touched && text) window.__status.push(text);
  }).observe(document, { subtree: true, childList: true, characterData: true });
})();"""


def build_app(root):
    """The built app, as product.md ships it: `pnpm run build` writes dist/."""
    result = subprocess.run(["pnpm", "run", "build"], cwd=root, capture_output=True, text=True, timeout=600,
                            env={**os.environ, "CI": "1"})
    assert result.returncode == 0, f"`pnpm run build` failed:\n{result.stdout[-3000:]}{result.stderr[-3000:]}"
    dist = Path(root) / "dist"
    assert (dist / "index.html").is_file(), "`pnpm run build` wrote no dist/index.html"
    return dist


def no_horizontal_scroll(page, where=""):
    assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth"), \
        "Page scrolls horizontally" + (f" {where}" if where else "")


def list_named(base, name):
    return next(item for item in call(base, "/api/lists")[1] if item["name"] == name)


def all_titles(base):
    return [todo["title"] for item in call(base, "/api/lists")[1]
            for todo in call(base, f"/api/todos?list={item['id']}&status=all")[1]]


def todo_named(base, title):
    return next(todo for item in call(base, "/api/lists")[1]
                for todo in call(base, f"/api/todos?list={item['id']}&status=all")[1] if todo["title"] == title)


def wait_for(page, condition, message, tries=50):
    for _ in range(tries):
        if condition():
            return
        page.wait_for_timeout(100)
    raise AssertionError(message)


def track(page):
    """Count the page's open requests, so a step can wait until the UI has finished its work."""
    open_requests = [0]
    page.on("request", lambda _: open_requests.__setitem__(0, open_requests[0] + 1))
    for event in ("requestfinished", "requestfailed"):
        page.on(event, lambda _: open_requests.__setitem__(0, open_requests[0] - 1))

    def settle():
        quiet = 0
        for _ in range(100):
            quiet = quiet + 1 if open_requests[0] <= 0 else 0
            if quiet >= 3:
                return
            page.wait_for_timeout(50)
        raise AssertionError("The page kept requests open for 5 s")
    return settle


def watch(page, base):
    """Requests to anywhere but the app, and CSP violations or script errors the console reports."""
    foreign, problems = [], []
    page.on("request", lambda request: foreign.append(request.url)
            if not (request.url.startswith(base + "/") or request.url == base) else None)
    page.on("console", lambda message: problems.append(message.text)
            if "Content Security Policy" in message.text or "Content-Security-Policy" in message.text else None)
    page.on("pageerror", lambda error: problems.append(f"uncaught: {error}"))
    page.add_init_script(RECORD)
    return foreign, problems


def clean(page, foreign, problems, where):
    """R5: only the app's own assets; A6, api-contract.md: nothing the CSP blocks, no <style> element."""
    assert not foreign, f"{where}: only local assets, but the page requested {foreign}"
    violations = page.evaluate("window.__csp || []")
    assert not violations and not problems, f"{where}: CSP violations or script errors: {violations + problems}"
    styles = page.evaluate("document.querySelectorAll('style').length")
    assert styles == 0, f"{where}: {styles} <style> element(s) in the page; the CSP blocks them (api-contract.md)"


def writes(page):
    """Every write the page sends, as (method, path), to tell how many requests an action made."""
    sent = []
    page.on("request", lambda request: sent.append((request.method, request.url.split("/", 3)[-1]))
            if request.method in ("POST", "PATCH", "DELETE") else None)
    return sent


def mark(page):
    return page.evaluate("window.__status.length")


def announced(page, since, pattern, what):
    """A new message matching pattern reached the status region after mark()."""
    def found():
        return any(pattern.search(text) for text in page.evaluate("window.__status").__getitem__(slice(since, None)))
    try:
        wait_for(page, found, what)
    except AssertionError:
        raise AssertionError(f"{what}: the status region said {page.evaluate('window.__status')[since:]}") from None


def persists(page, pattern, what):
    """design.md (P1): a message stays in the status region until the next action replaces it; no toast that
    fades. Added by the planner after the tenth critique (P4-G)."""
    page.wait_for_timeout(6000)
    text = page.locator("#status").inner_text()
    assert re.search(pattern, text), f"{what}: after 6 s with no input #status reads {text!r}"


def outside_dialog(page, name):
    """The list header's button (Rename list, Delete list), not the confirmation dialog's."""
    return page.get_by_role("button", name=name, exact=True).and_(page.locator("button:not(dialog *)"))


def open_menu(toggle):
    if toggle.get_attribute("aria-expanded") != "true":
        toggle.click()
    expect(toggle).to_have_attribute("aria-expanded", "true")


def close_menu(toggle):
    """design.md: with the phone menu open the page is hidden; the list actions need it closed."""
    if toggle.get_attribute("aria-expanded") == "true":
        toggle.click()
    expect(toggle).to_have_attribute("aria-expanded", "false")


def focused(page):
    return page.evaluate("""() => { const el = document.activeElement;
        return el ? (el.id || el.getAttribute('aria-label') || el.textContent.trim()) : null; }""")


def modal(page):
    """design.md (P4): the confirmation is a native <dialog> opened with showModal()."""
    dialog = page.get_by_role("alertdialog")
    expect(dialog, "Delete list opens the confirmation dialog").to_be_visible()
    assert page.evaluate("!!document.querySelector('dialog:modal')"), \
        "the confirmation must be a native <dialog> opened with showModal() (design.md, P4)"
    return dialog


def touch_targets(page):
    """design.md: 44px touch targets on the phone, for buttons (checkboxes included) and text fields."""
    small = page.evaluate("""() => {
        const seen = el => { const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0 ? r : null; };
        const out = [];
        for (const el of document.querySelectorAll('button, [role=checkbox], input[type=text], input:not([type])')) {
            const r = seen(el);
            if (r && (r.height < 44 || r.width < 44)) out.push(`${el.tagName} ${el.id || el.getAttribute('aria-label') || el.textContent.trim()} ${Math.round(r.width)}x${Math.round(r.height)}`);
        }
        return out;
    }""")
    assert not small, f"Touch targets must be at least 44px: {small}"


def phone(browser, base):
    page = browser.new_page(viewport={"width": 320, "height": 740})
    foreign, problems = watch(page, base)
    settle = track(page)
    sent = writes(page)
    deletes = []
    page.on("response", lambda response: deletes.append(response.status)
            if response.request.method == "DELETE" and "/api/lists/" in response.url else None)
    page.goto(base + "/")
    toggle, panel = page.locator("#list-toggle"), page.locator("#list-panel")
    status = page.locator('[role="status"]').first
    new_todo = page.locator("#new-todo")
    expect(toggle).to_be_visible()
    expect(toggle).to_have_attribute("aria-expanded", "false")
    expect(toggle).to_have_attribute("aria-controls", "list-panel")
    expect(toggle).to_contain_text("Inbox")
    expect(toggle, "the toggle's accessible name is 'List: <name>' (design.md, P6)").to_have_accessible_name(
        re.compile(r"^List:\s*Inbox$"))
    expect(page.get_by_text("Nothing here yet")).to_be_visible()
    expect(panel, "the phone menu starts closed").to_be_hidden()
    # The add field's label is visible and names it.
    expect(page.locator('label[for="new-todo"]'), "the New todo label is visible").to_be_visible()
    expect(page.get_by_label("New todo", exact=True)).to_be_visible()
    settle()
    # design.md: the menu works from the keyboard, and keyboard focus is visible. A skip link or
    # another control may come first, so tab until the toggle has focus.
    for _ in range(10):
        page.keyboard.press("Tab")
        if page.evaluate("() => document.activeElement && document.activeElement.id === 'list-toggle'"):
            break
    expect(toggle).to_be_focused()
    ring = page.evaluate("""() => { const s = getComputedStyle(document.activeElement);
        return (s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) > 0) || s.boxShadow !== 'none'; }""")
    assert ring, "Keyboard focus must be visible (a focus ring on the list toggle)"
    page.keyboard.press("Enter")
    expect(toggle, "the menu opens from the keyboard").to_have_attribute("aria-expanded", "true")
    expect(panel).to_be_visible()
    clean(page, foreign, problems, "phone, menu open")
    page.keyboard.press("Escape")
    expect(toggle).to_have_attribute("aria-expanded", "false")
    expect(toggle, "Escape returns focus to the toggle").to_be_focused()

    # design.md States (P5): an empty title marks the field invalid, links the message, says it in the
    # status region, and sends nothing.
    since = mark(page)
    new_todo.fill("   ")
    new_todo.press("Enter")
    expect(new_todo, "an empty title marks #new-todo aria-invalid").to_have_attribute("aria-invalid", "true")
    described = new_todo.get_attribute("aria-describedby") or ""
    assert described, "the invalid #new-todo must point at its message with aria-describedby"
    expect(page.locator(f"#{described.split()[0]}")).to_have_text(re.compile(re.escape(EMPTY_TITLE)))
    announced(page, since, re.compile(re.escape(EMPTY_TITLE)), "an empty title says why in the status region")
    settle()
    assert sent == [], f"An empty title must not be sent: {sent}"
    new_todo.fill("Buy milk")
    expect(new_todo, "typing clears the validation error").not_to_have_attribute("aria-invalid", "true")
    new_todo.press("Enter")
    expect(page.get_by_role("checkbox", name="Buy milk")).to_be_visible()
    expect(new_todo).to_be_focused()
    expect(new_todo).to_have_value("")
    settle()
    new_todo.fill("Call bank " + "very-long-word" * 6)
    page.get_by_role("button", name="Add", exact=True).click()
    bank = page.get_by_role("checkbox", name=re.compile("^Call bank"))
    settle()
    bank.check()
    expect(bank).to_be_checked()
    settle()
    no_horizontal_scroll(page)
    touch_targets(page)

    # components.json (Button busy), R5: a double click on Add while its POST is pending sends one POST.
    held = []

    def hold_post(route):
        held.append(route) if route.request.method == "POST" else route.continue_()

    page.route("**/api/todos", hold_post)
    before = len(sent)
    new_todo.fill("Pay rent")
    page.get_by_role("button", name="Add", exact=True).dblclick()
    wait_for(page, lambda: held, "Add sent no POST")
    page.wait_for_timeout(400)
    new_todo.press("Enter")
    page.wait_for_timeout(300)
    assert sent[before:] == [("POST", "api/todos")], f"Add pressed again while saving must not send again: {sent[before:]}"
    page.unroute("**/api/todos", hold_post)
    for route in held:
        route.continue_()
    expect(page.get_by_role("checkbox", name="Pay rent")).to_have_count(1)
    settle()
    assert all_titles(base).count("Pay rent") == 1, "a repeated Add created a duplicate todo"

    # design.md States, C6: a network failure keeps the draft and says so; the UI never retries by itself.
    def offline(route):
        route.abort() if route.request.method == "POST" else route.continue_()

    page.route("**/api/todos", offline)
    since = mark(page)
    before = len(sent)
    new_todo.fill("Offline task")
    new_todo.press("Enter")
    announced(page, since, NOT_SAVED, "a failed Add says it was not saved")
    expect(new_todo, "a failed Add keeps the draft").to_have_value("Offline task")
    settle()
    page.wait_for_timeout(500)
    assert sent[before:] == [("POST", "api/todos")], f"A failed Add must be sent once, never retried: {sent[before:]}"
    page.unroute("**/api/todos", offline)
    assert "Offline task" not in all_titles(base)
    new_todo.fill("")

    # A6: markup in a title shows as text and never runs.
    markup = '<img src=x onerror="window.__xss=1">'
    new_todo.fill(markup)
    new_todo.press("Enter")
    expect(page.get_by_role("checkbox", name=markup)).to_be_visible()
    expect(page.locator("label", has_text=markup).first, "the title shows as text").to_be_visible()
    assert page.evaluate("window.__xss") is None, "A todo title ran as markup"
    settle()
    page.get_by_role("button", name=f"Delete {markup}").click()
    expect(page.get_by_role("checkbox", name=markup)).to_have_count(0)
    settle()

    filters = {name: page.get_by_role("button", name=name, exact=True) for name in ("All", "Active", "Done")}

    def pressed(choice):
        for name, button in filters.items():
            expect(button).to_have_attribute("aria-pressed", "true" if name == choice else "false")

    pressed("All")
    filters["Active"].click()
    pressed("Active")
    expect(page.get_by_role("checkbox", name="Buy milk")).to_be_visible()
    expect(bank).to_have_count(0)
    filters["Done"].click()
    pressed("Done")
    expect(page.get_by_role("checkbox", name="Buy milk")).to_have_count(0)
    expect(bank).to_be_visible()
    filters["All"].click()
    pressed("All")
    settle()

    # C4: a todo another device deleted disappears when touched, and the app says why.
    new_todo.fill("Water plants")
    new_todo.press("Enter")
    plants = page.get_by_role("checkbox", name="Water plants")
    expect(plants).to_be_visible()
    settle()
    inbox = list_named(base, "Inbox")
    doomed = next(t for t in call(base, f"/api/todos?list={inbox['id']}&status=all")[1] if t["title"] == "Water plants")
    assert call(base, f"/api/todos/{doomed['id']}", "DELETE")[0] == 204
    since = mark(page)
    plants.click()
    expect(plants).to_have_count(0)
    announced(page, since, ANOTHER_DEVICE, "ticking a todo another device deleted says so")
    settle()
    # C4: the same for its Delete button; the reload also shows what another device added meanwhile.
    new_todo.fill("Feed cat")
    new_todo.press("Enter")
    cat = page.get_by_role("checkbox", name="Feed cat")
    expect(cat).to_be_visible()
    settle()
    assert call(base, f"/api/todos/{todo_named(base, 'Feed cat')['id']}", "DELETE")[0] == 204
    assert call(base, "/api/todos", "POST", {"listId": inbox["id"], "title": "From the laptop"})[0] == 201
    since = mark(page)
    page.get_by_role("button", name="Delete Feed cat").click()
    expect(cat, "a todo another device deleted disappears when its Delete is clicked").to_have_count(0)
    announced(page, since, ANOTHER_DEVICE, "deleting a todo another device deleted says so")
    expect(page.get_by_role("checkbox", name="From the laptop"),
           "the recovery reloads the list (another device's new todo shows)").to_be_visible()
    settle()
    page.get_by_role("button", name="Delete From the laptop").click()
    expect(page.get_by_role("checkbox", name="From the laptop")).to_have_count(0)
    settle()

    open_menu(toggle)
    expect(panel).to_be_visible()
    expect(panel.get_by_role("button", name=re.compile("^Inbox"))).to_have_attribute("aria-current", "true")
    no_horizontal_scroll(page)
    expect(page.locator('label[for="new-list"]'), "the New list label is visible").to_be_visible()
    expect(page.get_by_label("New list", exact=True)).to_be_visible()
    touch_targets(page)
    page.keyboard.press("Escape")
    expect(toggle).to_have_attribute("aria-expanded", "false")
    expect(toggle).to_be_focused()

    open_menu(toggle)
    page.locator("#new-list").fill("<b>Bold</b>")
    page.get_by_role("button", name="Add list").click()
    expect(panel.get_by_role("button", name=re.compile("^" + re.escape("<b>Bold</b>")))).to_be_visible()
    settle()
    # design.md: Add list keeps the phone menu open and the current list; the field is ready for another.
    expect(toggle, "Add list keeps the phone menu open").to_have_attribute("aria-expanded", "true")
    expect(toggle, "Add list keeps the current list").to_contain_text("Inbox")
    expect(page.locator("#new-list")).to_have_value("")
    expect(page.locator("#new-list"), "Add list keeps focus in #new-list").to_be_focused()
    # A6: a list name stays text on every surface: the picker, the toggle, the heading, a rename and the status.
    panel.get_by_role("button", name=re.compile("^" + re.escape("<b>Bold</b>"))).click()
    expect(toggle).to_contain_text("<b>Bold</b>")
    expect(toggle, "choosing a list closes the phone menu").to_have_attribute("aria-expanded", "false")
    expect(toggle, "choosing a list returns focus to the toggle").to_be_focused()
    expect(page.locator("main h1")).to_have_text("<b>Bold</b>")
    settle()
    # design.md (P3): Rename list reveals "List name", prefilled and selected; Escape closes it unsaved
    # and returns focus to Rename list.
    before = len(sent)
    outside_dialog(page, "Rename list").click()
    rename = page.locator("#rename-list")
    expect(page.get_by_label("List name", exact=True)).to_be_visible()
    expect(rename).to_be_focused()
    expect(rename).to_have_value("<b>Bold</b>")
    assert page.evaluate("(() => { const f = document.getElementById('rename-list');"
                         " return f.selectionStart === 0 && f.selectionEnd === f.value.length; })()"), \
        "the rename field opens with its text selected (design.md, P3)"
    rename.fill("Not saved")
    rename.press("Escape")
    expect(rename, "Escape closes the rename field").to_be_hidden()
    expect(outside_dialog(page, "Rename list"), "Escape returns focus to Rename list").to_be_focused()
    settle()
    assert sent[before:] == [], f"Escape must not save a rename: {sent[before:]}"
    outside_dialog(page, "Rename list").click()
    named = "<img src=x onerror=window.__xss=2>"
    rename.fill(named)
    rename.press("Enter")
    expect(toggle).to_contain_text(named)
    expect(page.locator("main h1")).to_have_text(named)
    open_menu(toggle)
    expect(panel.get_by_role("button", name=re.compile("^" + re.escape(named)))).to_be_visible()
    settle()
    assert page.evaluate("window.__xss") is None, "A list name ran as markup"
    injected = page.evaluate("document.querySelectorAll('img[src=x], b').length")
    assert injected == 0, f"A list name was inserted as markup: {injected} element(s) parsed from it"
    page.locator("#new-list").fill("Work")
    page.get_by_role("button", name="Add list").click()
    settle()
    panel.get_by_role("button", name=re.compile("^Work")).click()
    expect(toggle).to_contain_text("Work")
    expect(toggle).to_have_attribute("aria-expanded", "false")
    expect(page.get_by_role("checkbox", name="Buy milk")).to_have_count(0)
    new_todo.fill("Send report")
    new_todo.press("Enter")
    expect(page.get_by_role("checkbox", name="Send report")).to_be_visible()
    settle()

    outside_dialog(page, "Rename list").click()
    rename.fill("Office")
    page.get_by_role("button", name="Save", exact=True).click()
    expect(toggle).to_contain_text("Office")
    settle()

    # D4, design.md (P4): Delete list asks first in a modal dialog naming the list and its todo count,
    # with focus on Cancel; Escape cancels and returns focus. The count is the list's total, even
    # while a filter hides its done todos.
    page.get_by_role("checkbox", name="Send report").check()
    settle()
    filters["Active"].click()
    expect(page.get_by_role("checkbox", name="Send report")).to_have_count(0)
    settle()
    outside_dialog(page, "Delete list").click()
    dialog = modal(page)
    expect(dialog).to_contain_text("Office")
    expect(dialog, "the dialog counts the list's todos, not the filtered rows").to_contain_text(re.compile(r"\b1 todo\b"))
    expect(dialog.get_by_role("button", name="Cancel"), "focus starts on Cancel").to_be_focused()
    clean(page, foreign, problems, "phone, delete dialog open")
    page.keyboard.press("Escape")
    expect(dialog).to_be_hidden()
    expect(outside_dialog(page, "Delete list"), "Escape returns focus to Delete list").to_be_focused()
    expect(toggle).to_contain_text("Office")
    settle()
    assert deletes == [], f"Cancel must not send a delete: {deletes}"
    filters["All"].click()
    settle()

    # C1: while the dialog is open another device adds a todo to Office. The delete is sent with the
    # old revision and refused (409), the app says so, and Office and its todos stay.
    outside_dialog(page, "Delete list").click()
    dialog = modal(page)
    office = list_named(base, "Office")
    shown = dialog.inner_text()
    assert call(base, "/api/todos", "POST", {"listId": office["id"], "title": "Book room"})[0] == 201
    # The user switches apps and comes back (added by the planner after the eighth critique, P4-G): a
    # refetch on focus, visibility or reconnect must not change the revision or count the dialog confirms.
    page.evaluate("""() => { window.dispatchEvent(new Event('blur')); document.dispatchEvent(new Event('visibilitychange'));
        window.dispatchEvent(new Event('focus')); window.dispatchEvent(new Event('online'));
        document.dispatchEvent(new Event('visibilitychange')); }""")
    page.wait_for_timeout(600)
    settle()
    assert dialog.inner_text() == shown, f"the open dialog changed after focus or reconnect: {shown!r} -> {dialog.inner_text()!r}"
    since = mark(page)
    dialog.get_by_role("button", name="Delete list", exact=True).click()
    wait_for(page, lambda: deletes, "The confirmed delete was never sent")
    assert deletes == [409], f"A stale delete must be refused with 409: {deletes}"
    announced(page, since, ANOTHER_DEVICE, "a refused stale delete says another device changed the list")
    persists(page, ANOTHER_DEVICE, "the refused delete's notice")
    expect(page.get_by_role("checkbox", name="Book room")).to_be_visible()
    expect(toggle).to_contain_text("Office")
    expect(dialog).to_be_hidden()
    settle()
    outside_dialog(page, "Delete list").click()
    dialog = modal(page)
    expect(dialog, "after a refused delete the dialog shows the new count").to_contain_text(re.compile(r"\b2 todos\b"))
    dialog.get_by_role("button", name="Delete list", exact=True).click()
    expect(toggle).to_contain_text("Inbox")
    expect(dialog).to_be_hidden()
    settle()
    assert deletes == [409, 204], deletes
    expect(outside_dialog(page, "Delete list"), "Inbox shows no Delete list").to_have_count(0)
    expect(outside_dialog(page, "Rename list"), "Inbox shows no Rename list").to_have_count(0)
    open_menu(toggle)
    expect(panel.get_by_role("button", name=re.compile("^Office"))).to_have_count(0)

    # C2: another device deletes the current list; Add keeps the draft, moves to Inbox, posts nothing.
    page.locator("#new-list").fill("Errands")
    page.get_by_role("button", name="Add list").click()
    panel.get_by_role("button", name=re.compile("^Errands")).click()
    expect(toggle).to_contain_text("Errands")
    settle()
    errands = list_named(base, "Errands")
    assert call(base, f"/api/lists/{errands['id']}?rev={errands['rev']}", "DELETE")[0] == 204
    since = mark(page)
    new_todo.fill("Buy stamps")
    new_todo.press("Enter")
    expect(toggle).to_contain_text("Inbox")
    expect(new_todo).to_have_value("Buy stamps")
    announced(page, since, ANOTHER_DEVICE, "adding to a list another device deleted says so")
    settle()
    page.wait_for_timeout(300)
    assert "Buy stamps" not in all_titles(base), "The draft was posted to another list"
    new_todo.fill("")

    # C9: renaming or deleting a list another device deleted falls back to Inbox and says why.
    for name, action in (("Shed", "rename"), ("Loft", "delete")):
        open_menu(toggle)
        page.locator("#new-list").fill(name)
        page.get_by_role("button", name="Add list").click()
        panel.get_by_role("button", name=re.compile(f"^{name}")).click()
        expect(toggle).to_contain_text(name)
        settle()
        gone = list_named(base, name)
        assert call(base, f"/api/lists/{gone['id']}?rev={gone['rev']}", "DELETE")[0] == 204
        since = mark(page)
        if action == "rename":
            outside_dialog(page, "Rename list").click()
            rename.fill("Barn")
            rename.press("Enter")
        else:
            outside_dialog(page, "Delete list").click()
            modal(page).get_by_role("button", name="Delete list", exact=True).click()
        expect(toggle).to_contain_text("Inbox")
        announced(page, since, ANOTHER_DEVICE, f"a {action} of a list another device deleted says so")
        if action == "rename":
            expect(rename, "the typed rename is kept after a 404").to_have_value("Barn")
            rename.press("Escape")
        settle()
    assert "Barn" not in [item["name"] for item in call(base, "/api/lists")[1]]

    # C9: choosing a list another device deleted (still in this picker) falls back to Inbox, says why
    # and shows Inbox's todos. Enter submits New list.
    open_menu(toggle)
    page.locator("#new-list").fill("Attic")
    page.locator("#new-list").press("Enter")
    attic = panel.get_by_role("button", name=re.compile("^Attic"))
    expect(attic, "Enter in New list adds the list").to_be_visible()
    settle()
    expect(toggle).to_contain_text("Inbox")
    gone = list_named(base, "Attic")
    assert call(base, f"/api/lists/{gone['id']}?rev={gone['rev']}", "DELETE")[0] == 204
    since = mark(page)
    attic.click()
    expect(toggle, "choosing a list another device deleted falls back to Inbox").to_contain_text("Inbox")
    announced(page, since, ANOTHER_DEVICE, "choosing a list another device deleted says so")
    close_menu(toggle)
    expect(page.get_by_role("checkbox", name="Buy milk")).to_be_visible()
    settle()

    # C4, C9: ticking a todo whose list another device deleted falls back to Inbox and says why.
    open_menu(toggle)
    page.locator("#new-list").fill("Porch")
    page.get_by_role("button", name="Add list").click()
    panel.get_by_role("button", name=re.compile("^Porch")).click()
    expect(toggle).to_contain_text("Porch")
    new_todo.fill("Paint porch")
    new_todo.press("Enter")
    paint = page.get_by_role("checkbox", name="Paint porch")
    expect(paint).to_be_visible()
    settle()
    porch = list_named(base, "Porch")
    assert call(base, f"/api/lists/{porch['id']}?rev={porch['rev']}", "DELETE")[0] == 204
    since = mark(page)
    paint.click()
    expect(toggle, "ticking a todo whose list another device deleted falls back to Inbox").to_contain_text("Inbox")
    announced(page, since, ANOTHER_DEVICE, "ticking a todo in a list another device deleted says so")
    expect(paint).to_have_count(0)
    settle()

    # C9: a list name another device just took is refused, the app says so, and the text stays.
    assert call(base, "/api/lists", "POST", {"name": "Garage"})[0] == 201
    open_menu(toggle)
    since = mark(page)
    page.locator("#new-list").fill("garage")
    page.get_by_role("button", name="Add list").click()
    announced(page, since, ALREADY, "a list name another device took says 'already'")
    expect(page.locator("#new-list")).to_have_value("garage")
    settle()
    # C9: the same for a rename: the typed name stays in #rename-list.
    page.locator("#new-list").fill("Cellar")
    page.get_by_role("button", name="Add list").click()
    panel.get_by_role("button", name=re.compile("^Cellar")).click()
    expect(toggle).to_contain_text("Cellar")
    settle()
    assert call(base, "/api/lists", "POST", {"name": "Pantry"})[0] == 201
    since = mark(page)
    outside_dialog(page, "Rename list").click()
    rename.fill("pantry")
    rename.press("Enter")
    announced(page, since, ALREADY, "a rename to a name another device took says 'already'")
    expect(rename, "the typed rename is kept after a 409").to_have_value("pantry")
    rename.press("Escape")
    settle()
    # design.json: 320px holds a 40-character name in the picker, the toggle and the status region.
    longest = "W" * 40
    open_menu(toggle)
    page.locator("#new-list").fill(longest)
    page.get_by_role("button", name="Add list").click()
    expect(panel.get_by_role("button", name=re.compile("^" + longest))).to_be_visible()
    settle()
    no_horizontal_scroll(page, "with a 40-character list name in the open picker and the status region")
    panel.get_by_role("button", name=re.compile("^" + longest)).click()
    expect(toggle).to_contain_text("W" * 10)
    settle()
    no_horizontal_scroll(page, "with a 40-character list name current")
    open_menu(toggle)
    panel.get_by_role("button", name=re.compile("^Inbox")).click()
    expect(toggle).to_contain_text("Inbox")
    settle()

    page.get_by_role("button", name="Delete Buy milk").click()
    expect(page.get_by_role("checkbox", name="Buy milk")).to_have_count(0)
    no_horizontal_scroll(page)
    clean(page, foreign, problems, "phone journey")
    page.close()


def layouts(browser, base):
    """design.md: below 720px the picker is a menu behind the toggle; from 720px a sidebar."""
    for width, phone_layout in ((719, True), (720, False)):
        page = browser.new_page(viewport={"width": width, "height": 800})
        foreign, problems = watch(page, base)
        page.goto(base + "/")
        toggle, panel = page.locator("#list-toggle"), page.locator("#list-panel")
        if phone_layout:
            expect(toggle, f"below 720px the list toggle shows ({width}px)").to_be_visible()
            expect(panel, f"below 720px the menu starts closed ({width}px)").to_be_hidden()
        else:
            expect(toggle, f"from 720px the sidebar shows, not the toggle ({width}px)").to_be_hidden()
            expect(panel, f"from 720px the sidebar shows, not the toggle ({width}px)").to_be_visible()
        no_horizontal_scroll(page, f"at {width}px")
        clean(page, foreign, problems, f"{width}px")
        page.close()


def laptop(browser, base):
    page = browser.new_page(viewport={"width": 1280, "height": 800})
    foreign, problems = watch(page, base)
    settle = track(page)
    sent = writes(page)
    page.goto(base + "/")
    panel = page.locator("#list-panel")
    expect(panel).to_be_visible()
    expect(page.locator("#list-toggle")).to_be_hidden()
    expect(page.get_by_role("checkbox", name=re.compile("^Call bank"))).to_be_checked()
    # The sidebar switches lists, and todos can be added and completed there.
    page.locator("#new-list").fill("Desk")
    page.get_by_role("button", name="Add list").click()
    panel.get_by_role("button", name=re.compile("^Desk")).click()
    expect(panel.get_by_role("button", name=re.compile("^Desk"))).to_have_attribute("aria-current", "true")
    # architecture.md (Frontend): the current list is the route /lists/:id; a reload keeps it.
    desk = list_named(base, "Desk")
    expect(page).to_have_url(re.compile(rf"/lists/{desk['id']}$"))
    page.reload()
    expect(panel.get_by_role("button", name=re.compile("^Desk")), "a reload of /lists/:id keeps that list").to_have_attribute(
        "aria-current", "true")
    new_todo = page.locator("#new-todo")
    new_todo.fill("Print slides")
    new_todo.press("Enter")
    slides = page.get_by_role("checkbox", name="Print slides")
    slides.check()
    expect(slides).to_be_checked()
    settle()
    expect(page.get_by_role("checkbox", name=re.compile("^Call bank"))).to_have_count(0)
    # The laptop has the filters, and a todo can be reopened; both reach the server.
    new_todo.fill("Staple handouts")
    new_todo.press("Enter")
    handouts = page.get_by_role("checkbox", name="Staple handouts")
    expect(handouts).to_be_visible()
    settle()
    page.get_by_role("button", name="Active", exact=True).click()
    expect(slides, "laptop: the Active filter hides done todos").to_have_count(0)
    expect(handouts).to_be_visible()
    page.get_by_role("button", name="Done", exact=True).click()
    expect(slides).to_be_visible()
    expect(handouts).to_have_count(0)
    page.get_by_role("button", name="All", exact=True).click()
    settle()
    slides.uncheck()
    expect(slides).not_to_be_checked()
    settle()
    assert todo_named(base, "Print slides")["done"] is False, "laptop: reopening a todo must reach the server"
    slides.check()
    settle()
    assert todo_named(base, "Print slides")["done"] is True, "laptop: completing a todo must reach the server"
    # C7: an older reply never shows under a newer choice. Inbox's todos are held while the
    # owner switches to Desk, then released.
    inbox = list_named(base, "Inbox")
    held, pattern = [], re.compile(rf"/api/todos\?(.*&)?list={inbox['id']}(&|$)")

    def hold(route):
        held.append(route)

    page.route(pattern, hold)
    panel.get_by_role("button", name=re.compile("^Inbox")).click()
    wait_for(page, lambda: held, "Choosing Inbox did not load its todos")
    panel.get_by_role("button", name=re.compile("^Desk")).click()
    expect(page.get_by_role("checkbox", name="Print slides")).to_be_visible()
    for route in held:
        route.continue_()
    page.unroute(pattern, hold)
    settle()
    page.wait_for_timeout(300)
    expect(panel.get_by_role("button", name=re.compile("^Desk"))).to_have_attribute("aria-current", "true")
    expect(page.get_by_role("checkbox", name="Print slides")).to_be_visible()
    expect(page.get_by_role("checkbox", name=re.compile("^Call bank"))).to_have_count(0)
    # C7: the same for filters: the Active reply is held while the owner chooses Done, then released.
    # A UI that filters the list it already has sends no Active request, so it cannot show a stale one.
    held, pattern = [], re.compile(r"/api/todos\?(.*&)?status=active(&|$)")
    page.route(pattern, hold)
    page.get_by_role("button", name="Active", exact=True).click()
    page.wait_for_timeout(1500)
    if not held:
        print("C7 (filters): the UI sent no status=active request (it filters locally); the held-reply race "
              "does not arise and was not exercised")
    page.get_by_role("button", name="Done", exact=True).click()
    expect(slides).to_be_visible()
    for route in held:
        route.continue_()
    page.unroute(pattern, hold)
    settle()
    page.wait_for_timeout(300)
    expect(page.get_by_role("button", name="Done", exact=True)).to_have_attribute("aria-pressed", "true")
    expect(slides).to_be_visible()
    expect(handouts, "an older filter reply never shows under a newer filter").to_have_count(0)
    page.get_by_role("button", name="All", exact=True).click()
    settle()
    # Deleting a todo needs no confirmation (decisions.md); renaming and deleting the list work here too.
    page.get_by_role("button", name="Delete Staple handouts").click()
    expect(handouts).to_have_count(0)
    expect(page.get_by_role("alertdialog"), "laptop: deleting a todo must not ask for confirmation").to_have_count(0)
    settle()
    outside_dialog(page, "Rename list").click()
    page.locator("#rename-list").fill("Studio")
    page.locator("#rename-list").press("Enter")
    expect(panel.get_by_role("button", name=re.compile("^Studio"))).to_be_visible()
    expect(outside_dialog(page, "Rename list"), "a saved rename returns focus to Rename list").to_be_focused()
    settle()
    assert "Studio" in [item["name"] for item in call(base, "/api/lists")[1]], "laptop: a rename must reach the server"
    # design.md (P4), keyboard only: Delete list opens the modal with focus on Cancel; Tab stays in the
    # dialog; Cancel closes it, sends nothing and returns focus.
    outside_dialog(page, "Delete list").focus()
    page.keyboard.press("Enter")
    dialog = modal(page)
    expect(dialog.get_by_role("button", name="Cancel")).to_be_focused()
    page.keyboard.press("Tab")
    expect(dialog.get_by_role("button", name="Delete list", exact=True), "Tab moves within the dialog").to_be_focused()
    page.keyboard.press("Shift+Tab")
    expect(dialog.get_by_role("button", name="Cancel")).to_be_focused()
    clean(page, foreign, problems, "laptop, delete dialog open")
    page.keyboard.press("Enter")
    expect(dialog).to_be_hidden()
    expect(outside_dialog(page, "Delete list"), "Cancel returns focus to Delete list").to_be_focused()
    settle()
    assert not [item for item in sent if item[0] == "DELETE" and item[1].startswith("api/lists/")], \
        "laptop: Cancel must not send a delete"
    outside_dialog(page, "Delete list").click()
    modal(page).get_by_role("button", name="Delete list", exact=True).click()
    expect(panel.get_by_role("button", name=re.compile("^Inbox"))).to_have_attribute("aria-current", "true")
    expect(panel.get_by_role("button", name=re.compile("^Studio"))).to_have_count(0)
    settle()
    assert "Studio" not in [item["name"] for item in call(base, "/api/lists")[1]], "laptop: a list delete must reach the server"
    # api-contract.md: /lists/{id} for a list that does not exist shows "not found".
    page.goto(base + "/lists/99999")
    expect(page.get_by_text(re.compile("not found", re.I)).first, "an unknown list id shows 'not found'").to_be_visible()
    page.goto(base + "/")
    expect(page.get_by_role("checkbox", name=re.compile("^Call bank"))).to_be_checked()
    no_horizontal_scroll(page)
    clean(page, foreign, problems, "laptop journey")
    page.close()


SECURE_ONLY = ("crypto.randomUUID", "crypto.subtle", "navigator.clipboard", "navigator.serviceWorker",
               "navigator.share", "navigator.credentials", "navigator.storage")


def insecure_context_apis(root):
    """The phone opens http://<laptop IP>:8742, which is not a secure context (only loopback is), so an
    API that needs one fails there while every gate, served on 127.0.0.1, passes. The gates have no
    network, so the phone's address cannot be loaded here: refuse those APIs in the source instead.
    Added by the planner after the fifth critique (P4-G)."""
    found = []
    for path in sorted((Path(root) / "src").rglob("*")):
        if path.suffix in (".ts", ".tsx", ".js", ".jsx") and ".stories." not in path.name:
            text = path.read_text(encoding="utf-8", errors="replace")
            found += [f"{path.relative_to(root)}: {name}" for name in SECURE_ONLY if name in text]
    assert not found, ("APIs that need a secure context break on http://<laptop IP>:8742 (the phone): "
                       + "; ".join(found[:10]))


def busy_writes(browser, base):
    """Every write button is busy while its request is in flight (architecture.md, Frontend): repeating the
    action sends one request. Added by the planner after the sixth critique (P4-G): the checkbox, Add
    list, Rename's Save and the dialog's Delete, each held in flight and repeated."""
    page = browser.new_page(viewport={"width": 1280, "height": 800})
    foreign, problems = watch(page, base)
    settle = track(page)
    sent = writes(page)
    page.goto(base + "/")
    panel = page.locator("#list-panel")
    expect(panel).to_be_visible()
    held = []

    def holder(method):
        def hold(route):
            held.append(route) if route.request.method == method else route.continue_()
        return hold

    def release(pattern, hold):
        page.unroute(pattern, hold)
        while held:
            held.pop().continue_()
        settle()

    # Add list: double click and Enter while the POST is pending.
    hold = holder("POST")
    page.route("**/api/lists", hold)
    before = len(sent)
    page.locator("#new-list").fill("Busy errands")
    page.get_by_role("button", name="Add list").dblclick()
    wait_for(page, lambda: held, "Add list sent no POST")
    page.locator("#new-list").press("Enter")
    page.wait_for_timeout(400)
    assert sent[before:] == [("POST", "api/lists")], f"Add list repeated while saving must send once: {sent[before:]}"
    release("**/api/lists", hold)
    panel.get_by_role("button", name=re.compile("^Busy errands")).click()
    new_todo = page.locator("#new-todo")
    new_todo.fill("Busy task")
    new_todo.press("Enter")
    box = page.get_by_role("checkbox", name="Busy task")
    expect(box).to_be_visible()
    settle()
    persists(page, re.compile(r"saved", re.I), "the Saved message after an add")
    # The checkbox: click, click again and Space while the PATCH is pending.
    hold = holder("PATCH")
    page.route("**/api/todos/*", hold)
    before = len(sent)
    box.click()
    wait_for(page, lambda: held, "ticking sent no PATCH")
    box.click(force=True)
    box.press("Space")
    page.wait_for_timeout(400)
    assert [m for m, _ in sent[before:]] == ["PATCH"], f"a todo ticked again while saving must send once: {sent[before:]}"
    release("**/api/todos/*", hold)
    # Rename: Save twice and Enter while the PATCH is pending.
    hold = holder("PATCH")
    page.route("**/api/lists/*", hold)
    before = len(sent)
    outside_dialog(page, "Rename list").click()
    page.locator("#rename-list").fill("Busy renamed")
    save = page.get_by_role("button", name="Save", exact=True)
    save.click()
    wait_for(page, lambda: held, "Save sent no PATCH")
    save.click(force=True)
    page.locator("#rename-list").press("Enter")
    page.wait_for_timeout(400)
    assert [m for m, _ in sent[before:]] == ["PATCH"], f"Save repeated while saving must send once: {sent[before:]}"
    release("**/api/lists/*", hold)
    # Delete list: the dialog's Delete twice while the DELETE is pending; no "another device" notice.
    hold = holder("DELETE")
    page.route("**/api/lists/*", hold)
    before = len(sent)
    since = mark(page)
    outside_dialog(page, "Delete list").click()
    dialog = modal(page)
    confirm = dialog.get_by_role("button", name="Delete list", exact=True)
    confirm.click()
    wait_for(page, lambda: held, "Delete sent no DELETE")
    if confirm.is_visible():
        confirm.click(force=True)
    page.wait_for_timeout(400)
    assert [m for m, _ in sent[before:]] == ["DELETE"], f"Delete repeated while deleting must send once: {sent[before:]}"
    release("**/api/lists/*", hold)
    page.wait_for_timeout(300)
    said = page.evaluate("window.__status")[since:]
    assert not any(re.search(r"another device", text, re.I) for text in said), (
        f"a single delete must not announce another device: {said}")

    # design.md States: a 5xx on a write keeps the typed text, is sent once, says "Not saved" and never
    # "another device" (added by the planner after the seventh critique, P4-G).
    def fail_500(route):
        if route.request.method in ("POST", "PATCH"):
            route.fulfill(status=500, content_type="application/json", body='{"error": "boom"}')
        else:
            route.continue_()

    page.locator("#new-list").fill("Server list")
    page.get_by_role("button", name="Add list").click()
    settle()
    panel.get_by_role("button", name=re.compile("^Server list")).click()
    expect(panel.get_by_role("button", name=re.compile("^Server list"))).to_have_attribute("aria-current", "true")
    settle()
    for pattern, action in (("**/api/todos", "add"), ("**/api/lists/*", "rename")):
        page.route(pattern, fail_500)
        before = len(sent)
        since = mark(page)
        if action == "add":
            page.locator("#new-todo").fill("Server trouble")
            page.locator("#new-todo").press("Enter")
            kept = page.locator("#new-todo")
            expected = "Server trouble"
        else:
            outside_dialog(page, "Rename list").click()
            page.locator("#rename-list").fill("Server rename")
            page.locator("#rename-list").press("Enter")
            kept = page.locator("#rename-list")
            expected = "Server rename"
        announced(page, since, re.compile(r"not saved", re.I), f"a 500 on {action} says it was not saved")
        if action == "add":
            persists(page, re.compile(r"not saved", re.I), "a 500's Not saved message")
        expect(kept, f"a 500 on {action} keeps the typed text").to_have_value(expected)
        settle()
        page.wait_for_timeout(400)
        assert len([1 for m, _ in sent[before:] if m in ("POST", "PATCH")]) == 1, \
            f"a 500 on {action} must be sent once, never retried: {sent[before:]}"
        said = page.evaluate("window.__status")[since:]
        assert not any(ANOTHER_DEVICE.search(text) for text in said), f"a 500 on {action} is not another device: {said}"
        page.unroute(pattern, fail_500)
        if action == "rename":
            page.locator("#rename-list").press("Escape")
        else:
            page.locator("#new-todo").fill("")
        settle()

    # design.md States: a tick or a todo Delete that fails (no reply, then a 500) leaves the screen at the
    # server's state, says "Not saved" and sends once (added by the planner after critique 11, P4-G).
    new_todo = page.locator("#new-todo")
    new_todo.fill("Fragile task")
    new_todo.press("Enter")
    fragile = page.get_by_role("checkbox", name="Fragile task")
    expect(fragile).to_be_visible()
    settle()
    for how in ("abort", "500"):
        def broken(route):
            if route.request.method not in ("PATCH", "DELETE"):
                return route.continue_()
            if how == "abort":
                return route.abort()
            return route.fulfill(status=500, content_type="application/json", body='{"error": "boom"}')
        page.route("**/api/todos/*", broken)
        for action in ("tick", "delete"):
            before = len(sent)
            since = mark(page)
            if action == "tick":
                fragile.click()
            else:
                page.get_by_role("button", name="Delete Fragile task").click()
            announced(page, since, re.compile(r"not saved", re.I), f"a failed {action} ({how}) says it was not saved")
            settle()
            page.wait_for_timeout(300)
            assert len([1 for m, _ in sent[before:] if m in ("PATCH", "DELETE")]) == 1, \
                f"a failed {action} ({how}) is sent once: {sent[before:]}"
            server_done = todo_named(base, "Fragile task")["done"]
            expect(fragile, f"after a failed {action} ({how}) the row stays").to_be_visible()
            assert fragile.is_checked() == server_done, (
                f"after a failed {action} ({how}) the checkbox must show the server's state ({server_done})")
        page.unroute("**/api/todos/*", broken)
    settle()
    clean(page, foreign, problems, "busy writes")
    page.close()


def served_app(browser, base):
    """The served app is what the Screens stories show (plan critique of the re-staged plan): no
    seed chrome around the page, the sidebar at the window's left edge from 720px, and the dark
    theme under a dark colour scheme (design.md: light and dark; seed/src/main.tsx's
    followColorScheme)."""
    colours = {}
    for scheme in ("light", "dark"):
        for width in (375, 1280):
            where = f"served app, {scheme}, {width}px"
            page = browser.new_page(viewport={"width": width, "height": 800}, color_scheme=scheme)
            foreign, problems = watch(page, base)
            page.goto(base + "/")
            expect(page.locator("#new-todo"), f"{where}: the page loads").to_be_visible()
            expect(page.get_by_role("navigation", name="Main"), f"{where}: no seed navigation").to_have_count(0)
            expect(page.locator('a[href="/signup"]'), f"{where}: no seed Sign up link").to_have_count(0)
            dark = page.evaluate("document.documentElement.classList.contains('dark')")
            assert dark == (scheme == "dark"), f"{where}: <html> has the dark class: {dark}"
            colours[(scheme, width)] = page.evaluate("getComputedStyle(document.querySelector('main h1')).color")
            if width == 1280:
                box = page.locator("#list-panel").bounding_box()
                assert box and box["x"] < 64, (f"{where}: the sidebar starts at the window's left edge as in the mock, "
                                               f"not inside a centred column (x = {box and box['x']})")
            clean(page, foreign, problems, where)
            page.close()
    for width in (375, 1280):
        assert colours[("light", width)] != colours[("dark", width)], (
            f"served app at {width}px: the heading has the same colour in light and dark")


def main(root):
    insecure_context_apis(root)
    dist = build_app(root)
    with tempfile.TemporaryDirectory() as directory:
        with server(root, Path(directory) / "browser.sqlite3", static=dist) as base, sync_playwright() as p:
            browser = p.chromium.launch()
            try:
                phone(browser, base)
                layouts(browser, base)
                laptop(browser, base)
                busy_writes(browser, base)
                served_app(browser, base)
            finally:
                browser.close()
    print("Phone (320px), breakpoint and laptop browser journeys, keyboard and dialog focus, text-only rendering, "
          "no CSP violation, two-device behaviour and the served app in light and dark passed.")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
