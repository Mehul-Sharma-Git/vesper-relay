# Design kit

Vesper's read-only kit for the designer (P4-T2). `draft-design` copies it into the
designer's workspace as `kit/`; nothing the designer writes here is kept.

| File | Use |
| --- | --- |
| `sketch.py` | `python3 kit/sketch.py SPEC.json OUT_DIR`: hand-drawn first-round wireframes, one `OUT_DIR/<name>/wireframe.html` per direction. The spec format is in the file's docstring |
| `render.py` | `python3 kit/render.py PAGE.html --widths 375,1280 --themes light,dark --out DIR`: one full-page PNG per width and theme, plus a note of any element wider than the viewport. `vesper render` runs the same script in the sandbox |
| `fonts/PatrickHand-Regular.ttf` | Patrick Hand by Patrick Wagesreiter, from the Google Fonts repository (`ofl/patrickhand`), SIL Open Font License 1.1 (`fonts/OFL.txt`). `sketch.py` copies both next to each wireframe, so a render needs no network |

The sketch style comes from the wireframe generator used in the Pocket Todo test run
(`docs/plan/assets/wireframes/build.py`).
