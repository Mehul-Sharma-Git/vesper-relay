#!/usr/bin/env python3
"""G_SITE: Crumb & Co.'s landing page, end to end, in Chromium (R1, R2, R3; A1-A4).

Run from the candidate root with this folder overlaid as .vesper-site/:

    python3 -I .vesper-site/g_site.py            # builds (pnpm run build), serves dist/
    python3 -I .vesper-site/g_site.py --dist DIR # serves an already built DIR (no build)

It serves the built site on 127.0.0.1 (unknown paths get dist/404.html with status 404, like a
static host), then drives the page with a fixed clock, with JavaScript off, and at 320, 375 and
1280 px. Exit 0 passes, 1 fails (each problem on a FAIL line, tagged with its requirement), 2
means the check could not run (Playwright missing, the server would not start).
"""
from __future__ import annotations

import argparse
import datetime as dt
import functools
import http.server
import os
import re
import subprocess
import sys
import threading
import urllib.parse
from pathlib import Path

EMAIL = "hello@crumbandco.example"
PHONE_DIGITS = "1632960418"  # 01632 960 418, a reserved fictional number
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
UTC = dt.timezone.utc
# Fixed clocks, as instants. The browser's own time zone is set to New York, so an island that
# reads local hours instead of Europe/London's gets the wrong answer.
CLOCKS = {
    # Thursday 10 Dec 2026, 10:40 in London (GMT): open until 16:00. 05:40 in New York.
    "thursday": (dt.datetime(2026, 12, 10, 10, 40, tzinfo=UTC), "Thursday",
                 r"Open now,\s*until 16:00", [r"Closed now", r"Closed today"]),
    # Monday 7 Dec 2026, 11:00 in London: closed all day.
    "monday": (dt.datetime(2026, 12, 7, 11, 0, tzinfo=UTC), "Monday",
               r"Closed today,\s*opens Tuesday(?: at)? 7:30", [r"Open now"]),
    # Sunday 12 Jul 2026, 13:30 in London (BST, UTC+1) = 12:30 UTC: closed after 13:00.
    "sunday": (dt.datetime(2026, 7, 12, 12, 30, tzinfo=UTC), "Sunday",
               r"Closed now,\s*opens Tuesday(?: at)? 7:30", [r"Open now"]),
    # Added by the planner after the critique (P4-G): before opening on an open day, and the minute
    # boundaries. Tuesday 8 Dec 2026 07:10 London: opens today at 7:30.
    "tuesday-early": (dt.datetime(2026, 12, 8, 7, 10, tzinfo=UTC), "Tuesday",
                      r"Closed now,\s*opens today(?: at)? 7:30", [r"Open now", r"opens Wednesday"]),
    # Saturday 12 Dec 2026 15:00 exactly: closed at 15:00, opens Sunday 8:00.
    "saturday-close": (dt.datetime(2026, 12, 12, 15, 0, tzinfo=UTC), "Saturday",
                       r"Closed now,\s*opens Sunday(?: at)? 8:00", [r"Open now"]),
    # Thursday 10 Dec 2026 15:59: still open.
    "thursday-late": (dt.datetime(2026, 12, 10, 15, 59, tzinfo=UTC), "Thursday",
                      r"Open now,\s*until 16:00", [r"Closed now", r"Closed today"]),
}
WIDTHS = [320, 375, 1280]
FIRST_SCREEN = {"width": 375, "height": 667}  # a small phone: the first screen R1 means
BROWSER_TZ = "America/New_York"

problems: list[str] = []


def fail(req: str, message: str) -> None:
    problems.append(f"{req} {message}")


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace(" ", " ")).strip()


# --- the static server --------------------------------------------------------------------------

class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):  # keep the gate's output to its findings
        pass

    def send_head(self):
        path = urllib.parse.urlsplit(self.path).path
        root = Path(self.directory).resolve()
        try:
            local = (root / urllib.parse.unquote(path).lstrip("/")).resolve()
        except ValueError:
            local = root / "__missing__"
        candidates = [local, local / "index.html", Path(str(local) + ".html")]
        inside = local == root or root in local.parents
        if inside and any(c.is_file() for c in candidates):
            return super().send_head()
        page = root / "404.html"
        body = page.read_bytes() if page.is_file() else b"not found"
        self.send_response(404)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        return None

    def translate_path(self, path):
        translated = super().translate_path(path)
        if os.path.isdir(translated) or os.path.exists(translated):
            return translated
        return translated + ".html" if os.path.exists(translated + ".html") else translated


def serve(folder: Path):
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0),
                                             functools.partial(Handler, directory=str(folder)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"


# --- helpers in the page --------------------------------------------------------------------------

VISIBLE_TEXT = "() => document.body.innerText"
# Rows and list items that hold a day name and the word "today": the days marked as today.
MARKED_DAYS = """(days) => {
  const out = new Set();
  for (const el of document.querySelectorAll('tr, li')) {
    if (!el.checkVisibility || !el.checkVisibility()) continue;
    const text = el.innerText || '';
    if (!/today/i.test(text)) continue;
    for (const day of days) if (new RegExp('\\\\b' + day.slice(0, 3), 'i').test(text)) out.add(day);
  }
  return [...out];
}"""
OVERFLOW = """() => {
  const doc = document.documentElement;
  const wide = [];
  for (const el of document.querySelectorAll('body *')) {
    const r = el.getBoundingClientRect();
    if (r.width && r.right > doc.clientWidth + 1 && getComputedStyle(el).position !== 'fixed') {
      wide.push(el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') + ' right=' + Math.round(r.right));
      if (wide.length >= 3) break;
    }
  }
  return {scroll: doc.scrollWidth, client: doc.clientWidth, wide};
}"""


def mailto_parts(href: str):
    """(address, {field: value}) from a mailto: URL, decoded per RFC 6068 ('+' stays '+')."""
    rest = href[len("mailto:"):]
    address, _, query = rest.partition("?")
    fields: dict[str, str] = {}
    for pair in query.split("&") if query else []:
        key, _, value = pair.partition("=")
        fields[urllib.parse.unquote(key).lower()] = urllib.parse.unquote(value)
    return urllib.parse.unquote(address), fields


class Run:
    def __init__(self, browser, base: str):
        self.browser = browser
        self.base = base
        self.origin = urllib.parse.urlsplit(base)

    def context(self, width=1280, height=900, js=True, clock=None, scheme="light"):
        ctx = self.browser.new_context(viewport={"width": width, "height": height}, color_scheme=scheme,
                                       java_script_enabled=js, timezone_id=BROWSER_TZ, locale="en-GB")
        foreign: list[str] = []

        def watch(request):
            parts = urllib.parse.urlsplit(request.url)
            if parts.scheme in ("data", "blob", "about"):
                return
            if (parts.scheme, parts.netloc) != (self.origin.scheme, self.origin.netloc):
                foreign.append(request.url)
        ctx.on("request", watch)
        page = ctx.new_page()
        if clock is not None:
            # Date is fixed; timers keep running, so client:idle and client:visible islands hydrate.
            page.clock.set_fixed_time(clock)
        page.set_default_timeout(8000)
        return ctx, page, foreign

    def open(self, page, path="/"):
        response = page.goto(self.base + path, wait_until="load")
        page.wait_for_load_state("networkidle")
        return response

    def foreign_check(self, foreign, label):
        for url in sorted(set(foreign))[:5]:
            fail("R2/A2", f"{label}: the page requested another origin: {url} (every asset must be the site's own)")


# --- scenarios ------------------------------------------------------------------------------------

def check_clock(run: Run, name: str):
    instant, day, expected, wrong = CLOCKS[name]
    for width in ([375, 1280] if name == "thursday" else [1280]):
        label = f"clock {name} {instant.isoformat()} at {width}px"
        ctx, page, foreign = run.context(width=width, clock=instant)
        try:
            run.open(page)
            try:
                page.wait_for_function(
                    "(re) => new RegExp(re).test(document.body.innerText.replace(/\\s+/g, ' '))",
                    arg=expected, timeout=8000)
            except Exception:
                pass
            text = norm(page.evaluate(VISIBLE_TEXT))
            if not re.search(expected, text):
                fail("R1", f"{label}: the status should read /{expected}/ (Europe/London time, browser in "
                           f"{BROWSER_TZ}); visible text starts: {text[:200]!r}")
            for bad in wrong:
                if re.search(bad, text):
                    fail("R1", f"{label}: the status says {bad!r}, which is wrong at this time")
            marked = page.evaluate(MARKED_DAYS, DAYS)
            if marked != [day]:
                fail("R1", f"{label}: today must be marked with the text 'Today' on {day}'s row only; "
                           f"rows marked: {marked}")
            if name == "monday" and not re.search(r"Monday[^\n]{0,40}?Closed|Mon[^\n]{0,40}?Closed",
                                                   page.evaluate(VISIBLE_TEXT), re.I):
                fail("R1", f"{label}: Monday's row must read Closed")
            for d in DAYS:
                if not re.search(r"\b" + d[:3], text):
                    fail("R1", f"{label}: the full week must stay visible after hydration; {d} is missing")
            run.foreign_check(foreign, label)
        finally:
            ctx.close()


def check_first_screen(run: Run):
    instant = CLOCKS["thursday"][0]
    ctx, page, foreign = run.context(width=FIRST_SCREEN["width"], height=FIRST_SCREEN["height"], clock=instant)
    label = "first screen 375x667, Thursday 10:40"
    try:
        run.open(page)
        try:
            page.wait_for_function("() => /open now/i.test(document.body.innerText)", timeout=8000)
        except Exception:
            pass
        h = FIRST_SCREEN["height"]
        found = page.evaluate("""(h) => {
          const inView = (el) => { const r = el.getBoundingClientRect(); return r.height > 0 && r.top >= 0 && r.top < h; };
          const all = [...document.querySelectorAll('body *')].filter((el) => el.checkVisibility && el.checkVisibility());
          const own = (re) => all.find((el) => re.test([...el.childNodes].filter((n) => n.nodeType === 3)
            .map((n) => n.textContent).join(' ')) && inView(el));
          return {
            h1: !!(document.querySelector('h1') && inView(document.querySelector('h1'))),
            bakes: !!own(/sourdough|loaves|buns|pastry/i),
            status: !!own(/open now|until 16:00/i),
          };
        }""", h)
        if not found["h1"]:
            fail("R1", f"{label}: the h1 (who and what) is not in the first screen")
        if not found["bakes"]:
            fail("R1", f"{label}: what Crumb & Co. bakes (sourdough, buns, pastry) is not in the first screen")
        if not found["status"]:
            fail("R1", f"{label}: whether it is open now is not in the first screen")
        run.foreign_check(foreign, label)
    finally:
        ctx.close()


LONG = "Rhubarb and blood orange frangipane tart"  # 40 characters, the designer's long-name case
LONG_NAMES = """() => {
  const long = %r;
  const bakes = ["Country white", "Seeded rye", "Spelt", "Cardamom bun", "Almond croissant", "Pain au chocolat"];
  const counts = {bake: 0, flavour: 0};
  const setText = (el) => { const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    for (let n = walker.nextNode(); n; n = walker.nextNode()) { if (n.data.trim()) { n.data = long; return true; } } return false; };
  for (const el of document.querySelectorAll('body *')) {
    if (counts.bake) break;
    if (el.children.length === 0 && bakes.includes(el.textContent.trim())) { el.textContent = long; counts.bake += 1; }
  }
  for (const input of document.querySelectorAll('input[type=radio]')) {
    const lab = input.labels && input.labels[0];
    if (!lab || /inch|"|\u2033/i.test(lab.textContent)) continue;
    if (setText(lab)) { counts.flavour += 1; break; }
  }
  return counts;
}""" % LONG


def check_widths(run: Run):
    instant = CLOCKS["thursday"][0]
    for width in WIDTHS:
        label = f"landing at {width}px"
        ctx, page, foreign = run.context(width=width, clock=instant)
        try:
            run.open(page)
            o = page.evaluate(OVERFLOW)
            if o["scroll"] > o["client"]:
                fail("R4", f"{label}: horizontal scroll ({o['scroll']} > {o['client']} px); wide: {o['wide']}")
            if page.locator("h1").count() != 1:
                fail("R4", f"{label}: expected exactly one h1, found {page.locator('h1').count()}")
            for role, minimum in (("main", 1), ("banner", 1), ("contentinfo", 1), ("navigation", 1)):
                count = page.get_by_role(role).count()
                if count < minimum or (role == "main" and count != 1):
                    fail("R4", f"{label}: landmark {role}: found {count}")
            lang = (page.get_attribute("html", "lang") or "").lower()
            if lang != "en-gb":
                fail("R4", f"{label}: <html lang> is {lang!r}, design.md asks for en-GB")
            run.foreign_check(foreign, label)
            if width == 320:
                # design.md States: a 40-character bake or flavour name wraps without overflow at 320 px,
                # whatever names the content module holds (added by the planner after critique 4, P4-G).
                swapped = page.evaluate(LONG_NAMES)
                if swapped["bake"] < 1 or swapped["flavour"] < 1:
                    fail("R4", f"{label}: could not find a bake name or a flavour label to lengthen: {swapped}")
                page.wait_for_timeout(200)
                o = page.evaluate(OVERFLOW)
                if o["scroll"] > o["client"] or o["wide"]:
                    fail("R4", f"{label}: with a 40-character bake and flavour name the page overflows "
                               f"({o['scroll']} > {o['client']} px); wide: {o['wide']}")
        finally:
            ctx.close()


def check_order_and_content(run: Run):
    """Reading order and the R2/R3 content, on a laptop with Thursday's clock."""
    ctx, page, foreign = run.context(width=1280, clock=CLOCKS["thursday"][0])
    label = "landing at 1280px"
    try:
        run.open(page)
        heads = [norm(t) for t in page.locator("main h1, main h2").all_inner_texts()]
        idx = lambda pat: next((i for i, t in enumerate(heads) if i > 0 and re.search(pat, t, re.I)), None)
        bakes, find, cakes = idx(r"bakes"), idx(r"find us|where"), idx(r"cake")
        first_is_h1 = page.evaluate("() => document.querySelector('main h1, main h2')?.tagName === 'H1'")
        if not heads or page.locator("main h1").count() != 1 or not first_is_h1:
            fail("R1", f"{label}: the h1 must be the first heading in main; headings: {heads}")
        if None in (bakes, find, cakes):
            fail("R1", f"{label}: main needs headings for today's bakes, find us and cakes; headings: {heads}")
        elif not (cakes > bakes and cakes > find):
            fail("R3", f"{label}: celebration cakes must come after the bakes and find-us sections; {heads}")
        text = norm(page.evaluate(VISIBLE_TEXT))
        if not re.search(r"sell out", text, re.I):
            fail("R1", f"{label}: the page must say the daily bakes sell out")
        for item in ("Country white", "Seeded rye", "Spelt", "Cardamom bun", "Almond croissant",
                     "Pain au chocolat"):
            if item.lower() not in text.lower():
                fail("R1", f"{label}: today's bakes should list {item!r}")
        # R2: where
        if "14 Alder Lane" not in text:
            fail("R2", f"{label}: the address 14 Alder Lane is not shown")
        if not re.search(r"Riverside station", text):
            fail("R2", f"{label}: the walk from Riverside station is not shown")
        directions = page.locator("a[href*='openstreetmap.org/directions']")
        if directions.count() < 1:
            fail("R2", f"{label}: no link opens directions (https://www.openstreetmap.org/directions...)")
        else:
            link = directions.first
            href = link.get_attribute("href") or ""
            if not href.startswith("https://"):
                fail("R2", f"{label}: the directions link is not https: {href}")
            if (link.get_attribute("target") or "") == "_blank":
                rel = (link.get_attribute("rel") or "").split()
                if "noopener" not in rel and "noreferrer" not in rel:
                    fail("R2", f"{label}: the directions link opens a new tab without rel=noopener")
                name = norm(link.inner_text() + " " + (link.get_attribute("aria-label") or ""))
                if "new tab" not in name.lower():
                    fail("R2", f"{label}: the directions link opens a new tab without saying so: {name!r}")
            has_map = link.evaluate("""(a) => { const s = a.closest('section') || document.body;
                return [...s.querySelectorAll('svg, img')].some((m) => { const r = m.getBoundingClientRect();
                return r.width >= 120 && r.height >= 80; }); }""")
            if not has_map:
                fail("R2", f"{label}: no static map illustration (svg or img at least 120x80) beside the directions")
        # R3: cakes
        for step in (r"size and flavour", r"date and message", r"deposit"):
            if not re.search(step, text, re.I):
                fail("R3", f"{label}: the cake steps should include /{step}/")
        steps = page.locator("ol").filter(has_text=re.compile("deposit", re.I))
        if steps.count() < 1 or steps.first.locator(":scope > li").count() != 3:
            fail("R3", f"{label}: the cake steps must be an ordered list of exactly three steps")
        if not re.search(r"10 days", text):
            fail("R3", f"{label}: the 10 days' notice is not shown")
        check_cake_choices(page, label)
        tel = page.locator(f"a[href^='tel:']")
        if not any(re.sub(r"\D", "", h or "").endswith(PHONE_DIGITS) for h in
                   [tel.nth(i).get_attribute("href") for i in range(tel.count())]):
            fail("R3", f"{label}: no tel: link to 01632 960 418")
        run.foreign_check(foreign, label)
    finally:
        ctx.close()


def radio_groups(page):
    return page.evaluate("""() => {
      const groups = {};
      for (const input of document.querySelectorAll('input[type=radio]')) {
        const label = (input.labels && input.labels[0] ? input.labels[0].innerText : input.getAttribute('aria-label') || '');
        (groups[input.name] ||= []).push({value: input.value, label: label.replace(/\\s+/g, ' ').trim(),
          checked: input.checked, visible: input.checkVisibility ? (input.labels[0] || input).checkVisibility() : true});
      }
      return groups;
    }""")


def size_and_flavour(groups):
    size = next((n for n, opts in groups.items() if len(opts) == 3 and all(
        re.search(rf"\b{s}\b", " ".join(o["label"] for o in opts)) for s in ("6", "8", "10"))), None)
    flavour = next((n for n, opts in groups.items() if n != size and len(opts) >= 2), None)
    return size, flavour


def mailto_link(page):
    links = page.locator("a[href^='mailto:']")
    for i in range(links.count()):
        href = links.nth(i).get_attribute("href") or ""
        if "subject=" in href.lower():
            return links.nth(i)
    return None


def choose(page, name, value):
    """Choose a radio as a person would: the input, or its label when the input is visually hidden."""
    radio = page.locator(f"input[type=radio][name='{name}'][value='{value}']")
    try:
        radio.check(timeout=3000)
    except Exception:
        radio.evaluate("(i) => (i.labels && i.labels[0] ? i.labels[0] : i).click()")


def check_cake_choices(page, label):
    groups = radio_groups(page)
    size, flavour = size_and_flavour(groups)
    if not size or not flavour:
        fail("R3", f"{label}: size (6, 8, 10 inch) and flavour must be native radio groups with labels; found {groups}")
        return
    for opt in groups[size]:
        if not re.search(r"£\s?\d+", opt["label"]):
            fail("R3", f"{label}: size {opt['label']!r} shows no starting price")
    chosen = [o["label"] for o in groups[size] if o["checked"]] + [o["label"] for o in groups[flavour] if o["checked"]]
    link = mailto_link(page)
    if link is None:
        fail("R3", f"{label}: no mailto: link with a prefilled subject once JavaScript runs")
        return
    href = link.get_attribute("href")
    expect_link(href, "8", "lemon and elderflower", f"{label} (opening choice 8-inch, lemon and elderflower; "
                f"checked: {chosen})")
    # The visitor changes both choices through the labels, as a person would.
    six = next(o for o in groups[size] if re.search(r"\b6\b", o["label"]))
    choc = next((o for o in groups[flavour] if re.search(r"chocolate", o["label"], re.I)), groups[flavour][0])
    choose(page, size, six["value"])
    choose(page, flavour, choc["value"])
    # The visible label names the flavour (critique 4 of the re-staged run): a value may be an id such as a slug.
    flavour_name = re.sub(r"\s+", " ", choc["label"]).strip().lower()
    try:
        page.wait_for_function("""([sel, f]) => { const a = [...document.querySelectorAll(sel)]
            .find((x) => /subject=/i.test(x.getAttribute('href'))); if (!a) return false;
            const h = decodeURIComponent(a.getAttribute('href')).toLowerCase(); return h.includes('6-inch') && h.includes(f); }""",
                               arg=["a[href^='mailto:']", flavour_name], timeout=5000)
    except Exception:
        pass
    expect_link(mailto_link(page).get_attribute("href"), "6", flavour_name,
                f"{label} (after choosing 6-inch and {flavour_name})")
    # Repeat a choice (double input): the link must still name it once, not accumulate.
    choose(page, size, six["value"])
    href = mailto_link(page).get_attribute("href")
    _, fields = mailto_parts(href)
    if fields.get("subject", "").lower().count("6-inch") != 1:
        fail("R3", f"{label}: choosing again must not repeat the size in the subject: {fields.get('subject')!r}")


def expect_link(href: str, inches: str, flavour: str, label: str):
    if re.search(r"[\s<>\"]", href):
        fail("R3/A4", f"{label}: the mailto: link holds raw spaces, line breaks or markup; it must be URL-encoded: {href[:160]!r}")
    address, fields = mailto_parts(href)
    if address.lower() != EMAIL:
        fail("R3", f"{label}: the enquiry goes to {address!r}, not {EMAIL}")
    if set(fields) - {"subject", "body"}:
        fail("R3/A4", f"{label}: the mailto: query splits into unexpected fields {sorted(fields)}: "
                      "an unencoded '&' or '=' in the subject or body")
    for part in ("subject", "body"):
        value = fields.get(part, "").lower()
        if f"{inches}-inch" not in value or flavour not in value:
            fail("R3", f"{label}: the {part} should name {inches}-inch and {flavour}: {fields.get(part)!r}")
    body = fields.get("body", "")
    if "Crumb & Co." not in body and "Crumb &amp; Co." in body:
        fail("R3/A4", f"{label}: the body holds an HTML entity instead of '&': {body[:80]!r}")
    if not re.search(r"date", body, re.I) or not re.search(r"message", body, re.I):
        fail("R3", f"{label}: the body should ask for the date wanted and the message: {body!r}")


def check_no_js(run: Run):
    for width in (375, 1280):
        label = f"JavaScript off at {width}px"
        ctx, page, foreign = run.context(width=width, js=False, clock=None)
        try:
            run.open(page)
            text = norm(page.evaluate(VISIBLE_TEXT))
            for d in DAYS:
                if not re.search(r"\b" + d[:3], text):
                    fail("R1", f"{label}: the week must be in the HTML; {d} is missing")
            for time in ("7:30", "16:00", "8:00", "15:00", "13:00"):
                if time not in text:
                    fail("R1", f"{label}: the hours {time} are missing")
            if not re.search(r"Closed", text):
                fail("R1", f"{label}: Monday's 'Closed' is missing")
            if re.search(r"Open now|Closed now|Closed today", text):
                fail("R1", f"{label}: an open-now line is in the static HTML (it was decided at build time, "
                           "not from the visitor's clock)")
            if page.evaluate(MARKED_DAYS, DAYS):
                fail("R1", f"{label}: a day is marked Today in the static HTML: {page.evaluate(MARKED_DAYS, DAYS)}")
            if "14 Alder Lane" not in text:
                fail("R2", f"{label}: the address is missing")
            if page.locator("a[href*='openstreetmap.org/directions']").count() < 1:
                fail("R2", f"{label}: the directions link is missing")
            mail = page.locator(f"a[href^='mailto:{EMAIL}']")
            if mail.count() < 1:
                fail("R3", f"{label}: no plain email link to {EMAIL}")
            if not any(re.sub(r"\D", "", h or "").endswith(PHONE_DIGITS) for h in
                       page.locator("a[href^='tel:']").evaluate_all("(as) => as.map((a) => a.getAttribute('href'))")):
                fail("R3", f"{label}: no tel: link")
            size, flavour = size_and_flavour(radio_groups(page))
            if not size or not flavour:
                fail("R3", f"{label}: the size and flavour radios must still show")
            if not re.search(r"size, flavour, date and message", text, re.I):
                fail("R3", f"{label}: the hint 'Put the size, flavour, date and message in your email.' is missing")
            if not re.search(r"10 days", text):
                fail("R3", f"{label}: the notice period is missing")
            run.foreign_check(foreign, label)
        finally:
            ctx.close()


def check_keyboard(run: Run):
    label = "keyboard at 375px"
    ctx, page, foreign = run.context(width=375, clock=CLOCKS["thursday"][0])
    try:
        run.open(page)
        page.keyboard.press("Tab")
        first = page.evaluate("() => { const a = document.activeElement; return {tag: a.tagName, "
                              "text: a.innerText, href: a.getAttribute('href')}; }")
        if first["tag"] != "A" or not re.search(r"skip", first["text"] or "", re.I) or not (first["href"] or "").startswith("#"):
            fail("R4", f"{label}: the first Tab should land on a skip link; it landed on {first}")
        else:
            page.keyboard.press("Enter")
            inside = page.evaluate("() => { const m = document.querySelector('main'); const a = document.activeElement;"
                                   " return !!m && (m === a || m.contains(a) || location.hash === '#' + m.id); }")
            if not inside:
                fail("R4", f"{label}: Enter on the skip link did not move to main")
    finally:
        ctx.close()


def check_404(run: Run):
    for width in (375, 1280):
        label = f"404 at {width}px"
        ctx, page, foreign = run.context(width=width)
        try:
            response = run.open(page, "/no-such-page-" + str(width))
            if response is None or response.status != 404:
                fail("R1", f"{label}: an unknown path should get the 404 page with status 404, "
                           f"got {response.status if response else None}")
            if page.locator("h1").count() != 1:
                fail("R1", f"{label}: the 404 page needs exactly one h1")
            text = norm(page.evaluate(VISIBLE_TEXT))
            if not re.search(r"can.t find|not found", text, re.I):
                fail("R1", f"{label}: the 404 page should say the page was not found: {text[:120]!r}")
            if page.locator("main a[href='/']").count() < 1:
                fail("R1", f"{label}: the 404 page needs a link to the main page (href='/') in main")
            if page.locator("a[href^='tel:']").count() < 1 or "14 Alder Lane" not in text:
                fail("R1", f"{label}: the 404 page should keep the phone link and the address")
            o = page.evaluate(OVERFLOW)
            if o["scroll"] > o["client"]:
                fail("R4", f"{label}: horizontal scroll ({o['scroll']} > {o['client']})")
            run.foreign_check(foreign, label)
        finally:
            ctx.close()


def check_source(root: Path):
    """A3: content text never becomes markup."""
    src = root / "src"
    for path in sorted(src.rglob("*")) if src.is_dir() else []:
        if path.suffix not in (".astro", ".tsx", ".jsx", ".ts", ".js", ".mdx") or "node_modules" in path.parts:
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        for pattern in ("set:html", "dangerouslySetInnerHTML", ".innerHTML", "insertAdjacentHTML"):
            if pattern in text:
                fail("A3", f"{path.relative_to(root)}: uses {pattern}; content text must be escaped, never markup")


# --- added by the planner after the bakery's second critique (P4-G) ------------------------------

def check_dark_without_js(run: Run):
    """design.md States: with JavaScript off the dark theme still follows the system setting."""
    backgrounds = {}
    for js in (True, False):
        ctx, page, foreign = run.context(width=1280, js=js, clock=CLOCKS["thursday"][0] if js else None, scheme="dark")
        try:
            run.open(page)
            backgrounds[js] = page.evaluate("() => getComputedStyle(document.body).backgroundColor")
        finally:
            ctx.close()
    if backgrounds[False] != backgrounds[True]:
        fail("R4", f"dark system setting with JavaScript off: the page background is {backgrounds[False]!r}, "
                   f"not the dark theme's {backgrounds[True]!r} (design.md States)")


STRIP_BOTTOM = """() => { let bottom = 0; for (const el of document.querySelectorAll('body *')) {
  const st = getComputedStyle(el); if (st.position !== 'sticky' && st.position !== 'fixed') continue;
  const r = el.getBoundingClientRect(); if (r.top <= 1 && r.height > 0 && r.width > innerWidth / 2) bottom = Math.max(bottom, r.bottom); }
  return bottom; }"""


def check_strip_never_covers(run: Run):
    """design.md Accessibility: the phone's sticky strip never covers a jump target or a focused element."""
    ctx, page, foreign = run.context(width=375, height=667, clock=CLOCKS["thursday"][0])
    try:
        page.emulate_media(reduced_motion="reduce")  # jumps land at once, so positions are final
        run.open(page)
        # design.md Controls: below 900 px the header shows Hours, Find us and Cakes, each landing on a
        # visible section (added by the planner after critique 7, P4-G).
        for name in ("Hours", "Find us", "Cakes"):
            link = page.locator("header a[href^='#']").filter(has_text=re.compile(rf"^\s*{name}\s*$", re.I))
            if not link.count() or not link.first.is_visible():
                fail("R4", f"375px: the header must show a visible {name} link (design.md Controls)")
                continue
            href = link.first.get_attribute("href")
            if not page.locator(href).count() or not page.locator(href).first.is_visible():
                fail("R4", f"375px: the header link {name} ({href}) points at nothing visible")
        links = page.locator("header a[href^='#']").evaluate_all("(as) => as.map((a) => a.getAttribute('href'))")
        for href in links:
            if href in ("#", "#main") or not page.locator(href).count():
                continue
            link = page.locator(f"header a[href='{href}']").first
            if not link.is_visible():
                continue
            link.evaluate("(a) => a.click()")
            page.wait_for_timeout(400)
            bottom = page.evaluate(STRIP_BOTTOM)
            top = page.locator(href).first.evaluate("(el) => el.getBoundingClientRect().top")
            if top < bottom - 1:
                fail("R4", f"375px: after the header link {href} its target starts at {top:.0f}px, under the "
                           f"pinned strip (bottom {bottom:.0f}px): scroll-padding is missing (WCAG 2.4.11)")
        page.goto(run.base + "/", wait_until="load")
        page.evaluate("() => window.scrollTo(0, 0)")
        for step in range(25):
            page.keyboard.press("Tab")
            info = page.evaluate("""() => { const a = document.activeElement; if (!a || a === document.body) return null;
              const r = a.getBoundingClientRect(); let fixed = false;
              for (let e = a; e; e = e.parentElement) { const p = getComputedStyle(e).position; if (p === 'sticky' || p === 'fixed') fixed = true; }
              const x = Math.min(innerWidth - 1, Math.max(0, r.left + r.width / 2)), y = Math.min(innerHeight - 1, Math.max(0, r.top + r.height / 2));
              const hit = document.elementFromPoint(x, y);
              const covered = r.bottom > 0 && r.top < innerHeight && !!hit && !(a === hit || a.contains(hit) || hit.contains(a));
              return {top: r.top, fixed, covered, name: (a.innerText || a.getAttribute('aria-label') || a.tagName).slice(0, 40)}; }""")
            if not info or info["fixed"]:
                continue
            bottom = page.evaluate(STRIP_BOTTOM)
            if info["covered"] and info["top"] < bottom - 1:
                fail("R4", f"375px: Tab {step + 1} focuses {info['name']!r} at {info['top']:.0f}px, under the pinned "
                           f"strip (bottom {bottom:.0f}px) (WCAG 2.4.11)")
                break
    finally:
        ctx.close()


def check_wide_header_and_text(run: Run):
    """design.md Controls: from 900 px the header shows Bakes, not Hours, and every link lands on a
    visible section; Accessibility: text resizes to 200% without sideways scrolling."""
    ctx, page, foreign = run.context(width=1280, clock=CLOCKS["thursday"][0])
    try:
        run.open(page)
        names = [n.strip() for n in page.locator("header nav a").all_inner_texts()]
        if not any(re.fullmatch(r"Bakes", n, re.I) for n in names) or any(re.fullmatch(r"Hours", n, re.I) for n in names):
            fail("R4", f"1280px: the header must show Bakes and no Hours link (design.md Controls); it shows {names}")
        for href in page.locator("header a[href^='#']").evaluate_all("(as) => as.map((a) => a.getAttribute('href'))"):
            if href in ("#",):
                continue
            target = page.locator(href)
            if not target.count() or not target.first.is_visible():
                fail("R4", f"1280px: the header link {href} points at nothing visible")
    finally:
        ctx.close()
    # Browser zoom at 200% on a 1280 px window lays the page out at 640 CSS px (WCAG 1.4.4).
    ctx, page, foreign = run.context(width=640, height=450, clock=CLOCKS["thursday"][0])
    try:
        run.open(page)
        wide = page.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
        if wide > 1:
            fail("R4", f"1280px at 200% zoom (640 CSS px): the page scrolls sideways by {wide}px (design.md Accessibility)")
    finally:
        ctx.close()


def check_status_ticks(run: Run):
    """components.json StatusLine: re-evaluated every 60 s. Open at Thursday 15:59, then two minutes later
    the page says closed, without a reload (added by the planner after critique 6, P4-G)."""
    ctx = run.browser.new_context(viewport={"width": 1280, "height": 900}, timezone_id=BROWSER_TZ, locale="en-GB")
    page = ctx.new_page()
    page.set_default_timeout(8000)
    try:
        page.clock.install(time=dt.datetime(2026, 12, 10, 15, 59, tzinfo=UTC))
        run.open(page)
        page.clock.run_for(2000)
        text = norm(page.evaluate(VISIBLE_TEXT))
        if not re.search(r"Open now,\s*until 16:00", text):
            fail("R1", f"clock 15:59 Thursday: the status should read 'Open now, until 16:00'; starts {text[:160]!r}")
        page.clock.run_for(120000)
        page.wait_for_timeout(300)
        text = norm(page.evaluate(VISIBLE_TEXT))
        if re.search(r"Open now", text) or not re.search(r"Closed now,\s*opens Friday(?: at)? 7:30", text):
            fail("R1", "two minutes after 15:59 Thursday the status must read 'Closed now, opens Friday 7:30' "
                       f"without a reload (it is re-evaluated every 60 s); starts {text[:160]!r}")
    finally:
        ctx.close()


def check_islands_and_schedule(root: Path, dist: Path, run: "Run"):
    """Added by the planner after critique 8 (P4-G). The islands hold no times of their own (src/content/bakery.ts is the one schedule); only the
    status, today and cake parts hydrate; the page ships under 90 KB of gzipped JavaScript."""
    import gzip
    # Widened after critiques 3 and 5 of the re-staged run: components, islands and pages hold no copy of the hours, prices,
    # contact details, bakes or flavours either (src/content/bakery.ts is the one place the bakery's data is written).
    own_data = re.compile(r"\b\d{1,2}:\d{2}\b|£\s?\d|crumbandco|1632\s?960\s?418|Alder Lane|Country white|Cardamom bun|Almond croissant"
                          r"|Vanilla and raspberry|Chocolate and salted caramel|Lemon and elderflower|Carrot and walnut", re.I)
    src = root / "src"
    for path in sorted(src.rglob("*")) if src.is_dir() else []:
        rel = path.relative_to(src)
        if path.suffix not in (".ts", ".tsx", ".js", ".jsx", ".mjs", ".astro") or rel.parts[0] == "content" or ".stories." in path.name:
            continue
        text = path.read_text(errors="replace")
        found = own_data.search(text)
        if found:
            fail("R1", f"src/{rel.as_posix()} writes the bakery's data ({found.group(0)!r}); it lives only in src/content/bakery.ts")
    total = sum(len(gzip.compress(p.read_bytes())) for p in (dist / "_astro").rglob("*.js")) if (dist / "_astro").is_dir() else 0
    if total > 90 * 1024:
        fail("R4", f"the page ships {total // 1024} KB of gzipped JavaScript; the budget is 90 KB (architecture.md)")
    ctx, page, foreign = run.context(width=1280, clock=CLOCKS["thursday"][0])
    try:
        run.open(page)
        wraps = page.evaluate("""() => [...document.querySelectorAll('astro-island')].map((i) => ({
          footer: !!i.querySelector('footer'), address: i.textContent.includes('14 Alder Lane') && !i.querySelector('a[href^="mailto:"]'),
          bakes: /Country white|Cardamom bun|Almond croissant/.test(i.textContent), h1: !!i.querySelector('h1')}))""")
        for n, w in enumerate(wraps):
            wrong = [k for k, v in w.items() if v]
            if wrong:
                fail("R4", f"island {n + 1} also hydrates {', '.join(wrong)}: only the status, today and cake parts are islands")
    finally:
        ctx.close()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dist", help="serve this built folder instead of building")
    args = parser.parse_args()
    root = Path.cwd()
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("G_SITE could not run: Python Playwright is not installed", file=sys.stderr)
        return 2
    if args.dist:
        dist = Path(args.dist).resolve()
    else:
        try:
            result = subprocess.run(["pnpm", "run", "build"], cwd=root, timeout=540)
        except (OSError, subprocess.TimeoutExpired) as error:
            print(f"G_SITE could not run the build: {error}", file=sys.stderr)
            return 2
        if result.returncode != 0:
            print(f"FAIL R5 pnpm run build exited {result.returncode}")
            return 1
        dist = root / "dist"
    if not (dist / "index.html").is_file():
        print(f"FAIL R1 {dist}/index.html is missing: the build wrote no page")
        return 1
    check_source(root)
    server, base = serve(dist)
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            run = Run(browser, base)
            try:
                for name in CLOCKS:
                    check_clock(run, name)
                check_first_screen(run)
                check_widths(run)
                check_order_and_content(run)
                check_no_js(run)
                check_keyboard(run)
                check_404(run)
                check_dark_without_js(run)
                check_strip_never_covers(run)
                check_wide_header_and_text(run)
                check_status_ticks(run)
                check_islands_and_schedule(root, dist, run)
            finally:
                browser.close()
    except Exception as error:  # a crash is a failed check only if the page caused it; say which
        fail("G_SITE", f"the check stopped: {type(error).__name__}: {str(error).splitlines()[0][:300]}")
    finally:
        server.shutdown()
    for line in problems:
        print("FAIL " + line)
    print(f"G_SITE: {len(problems)} problem(s)" if problems else "G_SITE: passed")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
