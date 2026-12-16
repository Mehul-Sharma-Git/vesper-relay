"""Sketch-style first-round wireframes (P4-T2), from the generator used in the Pocket Todo test run.

    python3 kit/sketch.py SPEC.json OUT_DIR

writes OUT_DIR/<name>/wireframe.html for every direction in SPEC.json, with the bundled OFL
handwriting font (Patrick Hand) and its licence copied next to it, so a render needs no network.
Standard library only. SPEC.json:

    {"title": "Pocket Todo",
     "content": "Same content in every direction: Inbox (Buy milk, Call bank done), Work, Home",
     "directions": [
       {"name": "Tabs", "title": "A · Tabs on top",
        "phone": "<html for the 375 px frame>", "wide": "<html for the 1280 px frame>",
        "notes": ["what pin 1 marks", "what pin 2 marks"],
        "plus": "what this direction makes easy", "minus": "what it costs",
        "extra": "<optional html below the frames: states, a menu open, an error>"}]}

Classes for the frame HTML: box, btn, primary (hatched), hint, flex, grow, mb, chips (span.on),
seg (span.on), todo, cb, done, x, side, li (.on), count, group, gh, status, overlay, drawer, dialog,
r (position for a pin). pin(n) returns a numbered pin; put it inside an element with class r.
Keep the same believable content in every direction: a recolour is not another direction.
"""
import json
import shutil
import sys
from html import escape
from pathlib import Path

KIT = Path(__file__).resolve().parent
FONT = "PatrickHand-Regular.ttf"
FONT_FACE = ("@font-face { font-family:'Patrick Hand'; src:url('" + FONT + "') format('truetype'); }\n"
             "/* Patrick Hand: SIL Open Font License 1.1, see OFL.txt beside this file. */\n")

CSS = FONT_FACE + """
:root { --ink:#2a2a2a; --pencil:#6b6b6b; --red:#d0342c; --paper:#fbfaf5; --grid:#dfe6ee; }
* { box-sizing:border-box; }
body { margin:0; background:var(--paper);
  background-image:linear-gradient(var(--grid) 1px,transparent 1px),linear-gradient(90deg,var(--grid) 1px,transparent 1px);
  background-size:22px 22px; color:var(--ink);
  font-family:'Patrick Hand','Caveat','Bradley Hand','Marker Felt','Segoe Print','TeX Gyre Adventor',sans-serif; }
.sheet { padding:28px 34px 36px 74px; width:1220px; }
h1 { font-family:'Patrick Hand','Bradley Hand',cursive; font-size:44px; margin:0 0 2px; font-weight:400; }
.sub { color:var(--pencil); font-size:17px; margin:0 0 22px; }
.row { display:flex; gap:64px; align-items:flex-start; }
.cap { font-size:15px; color:var(--pencil); margin:8px 0 0 4px; letter-spacing:.5px; text-transform:uppercase; }
.rough { filter:url(#rough); }
.phone { width:290px; height:540px; border:2.5px solid var(--ink); border-radius:30px; padding:30px 14px 14px; position:relative; background:#fff; }
.phone:before { content:''; position:absolute; top:11px; left:50%; width:60px; height:6px; margin-left:-30px; border:2px solid var(--ink); border-radius:4px; }
.laptop { width:640px; height:400px; border:2.5px solid var(--ink); border-radius:10px 10px 0 0; padding:12px; position:relative; background:#fff; }
.base { width:720px; height:16px; border:2.5px solid var(--ink); border-radius:0 0 14px 14px; margin-left:-40px; }
.ui { font-size:15px; }
.r { position:relative; }
.box { border:2px solid var(--ink); border-radius:5px; padding:6px 8px; background:#fff; }
.hint { color:#9a9a9a; }
.btn { border:2px solid var(--ink); border-radius:6px; padding:5px 10px; display:inline-block; background:#fff; white-space:nowrap; }
.primary { background:repeating-linear-gradient(45deg,#bdbdbd 0 1.5px,#fff 1.5px 7px); }
.flex { display:flex; gap:8px; align-items:center; }
.grow { flex:1; }
.mb { margin-bottom:10px; }
.chips span { border:2px solid var(--ink); border-radius:16px; padding:3px 10px; margin-right:4px; white-space:nowrap; }
.chips span.on, .seg span.on { background:#2a2a2a; color:#fff; }
.seg { display:inline-flex; border:2px solid var(--ink); border-radius:6px; overflow:hidden; }
.seg span { padding:3px 11px; border-right:2px solid var(--ink); }
.seg span:last-child { border-right:0; }
.todo { display:flex; align-items:center; gap:9px; padding:8px 2px; border-top:1.5px dashed #b9b9b9; }
.cb { width:18px; height:18px; border:2px solid var(--ink); border-radius:3px; display:inline-flex; align-items:center; justify-content:center; font-size:15px; line-height:1; flex:none; }
.done { text-decoration:line-through; color:#888; }
.x { color:#777; margin-left:auto; font-size:17px; }
.side { border-right:2px solid var(--ink); padding-right:10px; width:170px; }
.li { padding:6px 6px; border-radius:5px; display:flex; justify-content:space-between; }
.li.on { background:repeating-linear-gradient(-45deg,#d6d6d6 0 1.5px,#fff 1.5px 6px); outline:2px solid var(--ink); }
.count { color:var(--pencil); }
.group { border-top:2px solid var(--ink); padding-top:6px; margin-top:8px; }
.gh { display:flex; justify-content:space-between; font-size:16px; }
.pin { position:absolute; width:26px; height:26px; border-radius:50%; border:2px solid var(--red); color:var(--red); background:var(--paper);
  font-size:15px; display:flex; align-items:center; justify-content:center; font-family:'TeX Gyre Adventor',sans-serif; font-weight:700; }
.pl { left:-60px; top:50%; margin-top:-13px; }
.top { top:18px; margin-top:0; }
.pr { right:-60px; top:50%; margin-top:-13px; }
.pin:after { content:''; position:absolute; top:11px; width:26px; border-top:2px dashed var(--red); }
.pl:after { left:24px; } .pr:after { right:24px; }
.notes { margin-top:24px; display:grid; grid-template-columns:1fr; gap:6px; font-size:18px; }
.notes div { display:flex; gap:10px; }
.notes b { color:var(--red); font-family:'TeX Gyre Adventor',sans-serif; min-width:22px; }
.verdict { margin-top:20px; display:flex; gap:22px; font-size:18px; }
.sticky { background:#fff3a6; padding:10px 14px; box-shadow:2px 3px 0 rgba(0,0,0,.15); transform:rotate(-1deg); flex:1; }
.sticky.minus { background:#ffd9cf; transform:rotate(.8deg); }
.overlay { position:absolute; inset:0; background:rgba(40,40,40,.18); border-radius:28px; }
.drawer { position:absolute; left:0; top:0; bottom:0; width:76%; background:#fff; border-right:2.5px solid var(--ink); border-radius:28px 0 0 28px; padding:32px 12px 12px; }
.dialog { position:absolute; left:22px; right:22px; top:170px; background:#fff; border:2.5px solid var(--ink); border-radius:10px; padding:14px; box-shadow:4px 5px 0 rgba(0,0,0,.18); }
.status { border:2px dashed var(--red); color:var(--red); border-radius:6px; padding:5px 8px; font-size:14px; }
.small .phone { width:230px; height:430px; overflow:hidden; }
.states { display:flex; gap:40px; margin-top:6px; }
"""

SVG = """<svg width="0" height="0" style="position:absolute"><filter id="rough"><feTurbulence type="fractalNoise" baseFrequency="0.035" numOctaves="2" seed="7"/><feDisplacementMap in="SourceGraphic" scale="2.2"/></filter></svg>"""


def pin(number, side="l"):
    """A numbered pin pointing at the element it sits in (side l or r)."""
    return f'<span class="pin p{side}">{number}</span>'


def frames(phone, wide):
    return (f'<div class="row"><div><div class="phone rough ui">{phone}</div><div class="cap">Phone · 375 px</div></div>'
            f'<div style="margin-left:40px"><div class="laptop rough ui">{wide}</div><div class="base rough"></div>'
            '<div class="cap">Laptop · 1280 px</div></div></div>')


def page(spec, direction):
    notes = "".join(f"<div><b>{index}</b><span>{escape(text)}</span></div>"
                    for index, text in enumerate(direction.get("notes", []), 1))
    title = escape(direction.get("title") or direction["name"])
    return (f'<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
            f"<title>{escape(spec.get('title', ''))} · {title}</title><style>{CSS}</style></head><body>{SVG}"
            f'<div class="sheet"><h1>{title}</h1><p class="sub">{escape(spec.get("content", ""))}</p>'
            f'{frames(direction["phone"], direction["wide"])}{direction.get("extra", "")}'
            f'<div class="notes">{notes}</div><div class="verdict">'
            f'<div class="sticky">＋ {escape(direction.get("plus", ""))}</div>'
            f'<div class="sticky minus">－ {escape(direction.get("minus", ""))}</div></div></div></body></html>')


def build(spec, out):
    directions = spec.get("directions")
    if not (isinstance(directions, list) and directions):
        raise SystemExit("SPEC.json needs a nonempty directions list")
    written = []
    for direction in directions:
        name = direction.get("name", "")
        if not (isinstance(name, str) and name.strip() == name and name and "/" not in name
                and name not in (".", "..")):
            raise SystemExit(f"Bad direction name {name!r}: it becomes a folder name")
        for key in ("phone", "wide"):
            if not isinstance(direction.get(key), str):
                raise SystemExit(f"Direction {name} needs {key} HTML")
        folder = Path(out) / name
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "wireframe.html").write_text(page(spec, direction), encoding="utf-8")
        shutil.copyfile(KIT / "fonts" / FONT, folder / FONT)
        shutil.copyfile(KIT / "fonts" / "OFL.txt", folder / "OFL.txt")
        written.append(str(folder / "wireframe.html"))
    return written


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: python3 kit/sketch.py SPEC.json OUT_DIR")
    print("\n".join(build(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")), sys.argv[2])))
