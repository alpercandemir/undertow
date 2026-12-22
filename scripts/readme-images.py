#!/usr/bin/env python3
"""Draw the README images. The charts read their numbers from the tables in evaluation/.

Run without arguments to write docs/assets. Use --check to compare the committed images instead.
"""
import argparse
from html import escape
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "docs/assets"
SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace"
THEMES = {
    "light": {"ink": "#1f2328", "muted": "#59636e", "accent": "#257de0", "rest": "#d1d9e0", "box": "#f6f8fa"},
    "dark": {"ink": "#f0f6fc", "muted": "#9198a1", "accent": "#338ced", "rest": "#3d444d", "box": "#151b23"},
}
WIDTH = 800


def table(name):
    """Read the first table of an evaluation page as {row: [(shown, all), ...]}."""
    rows = {}
    for line in (ROOT / "evaluation" / name).read_text(encoding="utf-8").splitlines():
        cells = [cell.strip(" *") for cell in line.strip("|").split("|")]
        if line.startswith("|") and (counts := re.findall(r"(\d+) / (\d+)", line)):
            rows[cells[0]] = [(int(shown), int(total)) for shown, total in counts]
        elif rows:
            return rows
    raise ValueError(f"evaluation/{name} has no table with counts")


def text(x, y, content, size, color, weight=400, anchor="start", family=SANS):
    return (f'<text x="{x}" y="{y}" font-family="{family}" font-size="{size}" font-weight="{weight}" '
            f'fill="{color}" text-anchor="{anchor}" xml:space="preserve">{escape(content)}</text>')


def squares(positions, size, color):
    """Draw squares as one path. The stroke rounds their corners."""
    path = "".join(f"M{x + 1} {y + 1}h{size - 2}v{size - 2}h{2 - size}z" for x, y in positions)
    return f'<path d="{path}" fill="{color}" stroke="{color}" stroke-width="2" stroke-linejoin="round"/>' if path else ""


def picture(height, title, parts, style=""):
    return "\n".join([f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {height}" role="img">',
                      f"<title>{escape(title)}</title>", *([f"<style>{style}</style>"] if style else []),
                      *filter(None, parts), "</svg>"]) + "\n"


def legend(y, colors, unit):
    return [squares([(0, y - 13)], 14, colors["accent"]), text(22, y, f"{unit} that Undertow showed", 16, colors["muted"]),
            squares([(310, y - 13)], 14, colors["rest"]), text(332, y, f"{unit} that it missed", 16, colors["muted"])]


def injected_bugs(colors):
    failing, careful, weakened, unreached = table("injected-bugs.md")["Total"]
    rows = (("The tests run the code but check nothing", weakened), ("Careful tests let the bug through", careful),
            ("No test runs the code", unreached), ("The tests already fail", failing))
    parts, y = legend(18, colors, "A bug"), 62
    for label, (shown, total) in rows:
        cells = [(12 * (index // 5), y + 14 + 12 * (index % 5)) for index in range(total)]
        parts += [text(0, y, label, 19, colors["ink"], 600),
                  squares(cells[:shown], 10, colors["accent"]), squares(cells[shown:], 10, colors["rest"]),
                  text(WIDTH, y + 44, f"{shown / total:.0%}", 32, colors["ink"], 600, "end"),
                  text(WIDTH, y + 68, f"{shown} of {total}", 16, colors["muted"], anchor="end")]
        y += 112
    return picture(y - 32, "Bugs that Undertow showed: " + ", ".join(
        f"{label} {shown} of {total}" for label, (shown, total) in rows), parts)


def pull_requests(colors):
    parts, summary = legend(18, colors, "A change"), []
    for x, title, name in ((0, "First four projects", "heldout.md"), (420, "Four more projects", "heldout-2.md")):
        rows = table(name)
        (shown, total), (reported, controls) = rows.pop("Total")
        parts += [text(x, 72, title, 19, colors["ink"], 600),
                  text(x + 380, 72, f"{shown} of {total}", 24, colors["ink"], 600, "end")]
        for index, (project, (count, *_)) in enumerate(rows.items()):
            y = 98 + 34 * index
            cells = [(x + 150 + 26 * place, y) for place in range(count[1])]
            parts += [text(x, y + 16, project, 17, colors["ink"]),
                      squares(cells[:count[0]], 20, colors["accent"]), squares(cells[count[0]:], 20, colors["rest"])]
        parts.append(text(x, 256, f"False alarm on {reported} of {controls} that change nothing", 16, colors["muted"]))
        summary.append(f"{title} {shown} of {total}")
    return picture(268, "Known changes that Undertow showed: " + ", ".join(summary), parts)


def how_it_works(colors):
    def box(x, y, width, height, title, *lines):
        return [f'<rect x="{x + 1}" y="{y + 1}" width="{width - 2}" height="{height - 2}" rx="10" fill="{colors["box"]}" '
                f'stroke="{colors["rest"]}" stroke-width="1.5"/>', text(x + 16, y + 32, title, 18, colors["ink"], 600),
                *(text(x + 16, y + 58 + 21 * index, line, 15, colors["muted"]) for index, line in enumerate(lines))]

    def arrow(path, x, y):
        return (f'<path d="{path}" fill="none" stroke="{colors["accent"]}" stroke-width="2"/>'
                f'<path d="M{x - 9} {y - 6}L{x} {y}L{x - 9} {y + 6}z" fill="{colors["accent"]}"/>')

    return picture(200, "Your tests run on the old and the new code. Undertow compares the results and repeats them.", [
        *box(0, 40, 170, 120, "Your tests", "as they were before", "the change"),
        arrow("M170 86C200 86 190 42 214 42", 220, 42), arrow("M170 114C200 114 190 158 214 158", 220, 158),
        *box(220, 0, 150, 84, "Old code", "2 passed"), *box(220, 116, 150, 84, "New code", "2 passed"),
        arrow("M370 42C400 42 390 86 414 86", 420, 86), arrow("M370 158C400 158 390 114 414 114", 420, 114),
        *box(420, 40, 170, 120, "Compare", "every result that", "the tests received"),
        arrow("M590 100H624", 630, 100), *box(630, 40, 170, 120, "Repeat", "and leave out what", "varies by itself")])


def hero():
    """Show the output of version 0.10.0 for a one-character change. Each step lights up, but is always readable."""
    ink, muted, blue = "#e6edf3", "#8b9bb0", "#6cb6ff"
    steps = (
        (("$ git diff", ink), ("-    return 0 if total >= 50 else 5", "#ff9492"),
         ("+    return 0 if total > 50 else 5", "#6bd089")),
        (("$ pytest -q", ink), ("2 passed", "#6bd089")),
        (("$ undertow try", ink), ("Changed, and your tests still pass", blue), ("", ink),
         ("  1  shop.order_total([20, 30])", ink), ("     before  50", ink), ("     after   55", ink),
         ("     seen in tests/test_shop.py::test_order_total", muted)),
    )
    notes = {"+    return 0 if total > 50 else 5": "One character changes.", "2 passed": "The tests are happy.",
             "     after   55": "An order of exactly 50 now pays for shipping."}
    parts = [f'<rect width="{WIDTH}" height="452" rx="14" fill="#0a1628"/>',
             '<clipPath id="card"><rect width="800" height="452" rx="14"/></clipPath><g clip-path="url(#card)">'
             '<path d="M0 420C130 380 250 380 400 414S670 448 800 398V452H0z" fill="#257de0" opacity=".28"/>'
             '<path d="M0 440C160 408 280 448 430 436S690 408 800 430V452H0z" fill="#22d3ee" opacity=".3"/></g>',
             *(f'<circle cx="{x}" cy="24" r="6" fill="#2b3d57"/>' for x in (28, 48, 68))]
    y = 66
    for index, step in enumerate(steps):
        parts.append(f'<g class="step" style="animation-delay:{(0.1, 1, 1.9)[index]}s">')
        for line, color in step:
            if line:
                parts.append(text(28, y, line, 17, color, 600 if line.startswith("$") else 400, family=MONO))
            if line in notes:
                parts.append(text(WIDTH - 28, y, notes[line], 16, muted, anchor="end"))
            y += 25
        parts.append("</g>")
        y += 14
    return picture(452, "A one-character change passes the tests. Undertow shows that order_total([20, 30]) "
                   "changed from 50 to 55.", parts,
                   "@keyframes in{from{opacity:.2}}.step{animation:in .7s ease-out backwards}"
                   "@media(prefers-reduced-motion:reduce){.step{animation:none}}")


def images():
    yield "readme-hero.svg", hero()
    for theme, colors in THEMES.items():
        for draw in (how_it_works, injected_bugs, pull_requests):
            yield f"readme-{draw.__name__.replace('_', '-')}-{theme}.svg", draw(colors)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Fail if a committed image differs from the evaluation")
    check = parser.parse_args().check
    outdated = []
    for name, content in images():
        path = ASSETS / name
        if not check:
            path.write_text(content, encoding="utf-8")
        elif not path.is_file() or path.read_text(encoding="utf-8") != content:
            outdated.append(name)
    if outdated:
        print("Run python3 scripts/readme-images.py. Outdated:", *outdated, file=sys.stderr)
    return bool(outdated)


if __name__ == "__main__":
    raise SystemExit(main())
