"""Screenshot a page at each width and colour scheme (P4-T2): `vesper render` runs this inside the
sandbox (Python Playwright and its Chromium are in the image); the designer runs it directly while
drafting.

    python3 kit/render.py PAGE.html|URL --widths 375,1280 --themes light,dark --out DIR [--name NAME]

writes DIR/NAME-<width>-<theme>.png (full page) for every width and theme. NAME defaults to the
page's file name without its extension. The theme sets prefers-color-scheme; the page itself
decides what dark looks like. It also prints any element wider than the viewport (horizontal
overflow), the most common layout break at 375 px.
"""
import argparse
import re
import sys
from pathlib import Path

OVERFLOW = """() => {
  const width = document.documentElement.clientWidth, found = [];
  for (const el of document.querySelectorAll('body *')) {
    const box = el.getBoundingClientRect();
    if (box.width && box.right > width + 1) found.push(el.tagName.toLowerCase() + (el.id ? '#' + el.id : ''));
  }
  return found.slice(0, 10);
}"""


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("target")
    parser.add_argument("--widths", default="375,1280")
    parser.add_argument("--themes", default="light,dark")
    parser.add_argument("--out", required=True)
    parser.add_argument("--name")
    args = parser.parse_args(argv)
    widths = [int(item) for item in args.widths.split(",")]
    themes = args.themes.split(",")
    if any(theme not in ("light", "dark") for theme in themes):
        parser.error("--themes takes light, dark or both")
    if "://" in args.target:
        url, name = args.target, args.name or "page"
    else:
        path = Path(args.target).resolve()
        if path.is_dir():
            path = path / "index.html"
        url, name = path.as_uri(), args.name or path.stem
    name = re.sub(r"[^A-Za-z0-9_.-]+", "-", name)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("Playwright for Python is missing: render inside the sandbox (vesper render), or "
              "pip install playwright && python3 -m playwright install chromium", file=sys.stderr)
        return 3
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            for theme in themes:
                for width in widths:
                    context = browser.new_context(viewport={"width": width, "height": 900}, color_scheme=theme,
                                                  device_scale_factor=1)
                    page = context.new_page()
                    page.goto(url, wait_until="load")
                    page.wait_for_timeout(250)
                    wide = page.evaluate(OVERFLOW)
                    target = out / f"{name}-{width}-{theme}.png"
                    page.screenshot(path=str(target), full_page=True)
                    print(target.name + (f"  overflow: {', '.join(wide)}" if wide else ""))
                    context.close()
        finally:
            browser.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
