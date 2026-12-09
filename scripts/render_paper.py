#!/usr/bin/env python3
r"""Render a PHOS paper from markdown to typeset HTML, ready to print to PDF.

There is no LaTeX, pandoc or typst on the build machine, and adding a dependency to render a
handful of papers a year is not worth it. This handles exactly the markdown PHOS papers use:
headings, paragraphs, tables, ordered and unordered lists, bold, italics, inline code and links.
Anything else is passed through as a paragraph.

The first ``#`` heading becomes the title. The text between it and the first ``##`` section
becomes the abstract block, so a paper should open with ``## Abstract`` and that heading is
dropped from the output.

Usage::

    python3 scripts/render_paper.py docs/paper/<name>.md /tmp/<name>.html \\
        --author "Elijah Agumba" --date "9 December 2026"
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless --disable-gpu \\
        --no-pdf-header-footer --print-to-pdf=docs/paper/<name>.pdf \\
        --virtual-time-budget=4000 "file:///tmp/<name>.html"
"""

from __future__ import annotations

import argparse
import html
import pathlib
import re
import sys
from typing import Final

#: Print stylesheet. Warm paper, serif body, sans headings, booktabs-style rules.
CSS: Final = """
@page { size: A4; margin: 24mm 22mm 22mm 22mm; @bottom-center { content: counter(page); } }
html { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body { background:#FDFCFA; color:#1F1E1D; margin:0;
  font-family:"Charter","Georgia","Iowan Old Style",serif;
  font-size:10.4pt; line-height:1.52; text-rendering:optimizeLegibility; }
.wrap { max-width: 166mm; margin: 0 auto; }
h1 { font-family:"Avenir Next","Helvetica Neue",sans-serif; font-weight:600;
  font-size:21pt; line-height:1.18; letter-spacing:-0.012em; margin:0 0 6mm 0;
  color:#141413; max-width: 150mm; }
.byline { font-family:"Avenir Next","Helvetica Neue",sans-serif; font-size:9.2pt;
  color:#4A4844; margin:0; letter-spacing:0.01em; }
.byline strong { font-weight:600; color:#1F1E1D; }
.rule { border:0; border-top:2px solid #CC785C; width:46mm; margin:7mm 0 7mm 0; }
h2 { font-family:"Avenir Next","Helvetica Neue",sans-serif; font-weight:600;
  font-size:11.6pt; margin:9mm 0 2.4mm 0; color:#141413; letter-spacing:-0.004em;
  break-after:avoid; page-break-after:avoid; }
h2 .secno { color:#CC785C; font-variant-numeric:tabular-nums; margin-right:2.6mm; }
h3 { font-family:"Avenir Next","Helvetica Neue",sans-serif; font-weight:600;
  font-size:10.1pt; margin:6mm 0 1.8mm 0; color:#2C2A27;
  break-after:avoid; page-break-after:avoid; }
p { margin:0 0 3.1mm 0; text-align:left; hyphens:none; }
strong { font-weight:600; color:#141413; }
code { font-family:"SF Mono","Menlo",monospace; font-size:8.7pt;
  background:#F2F0EA; padding:0.6mm 1.1mm; border-radius:1.6px; color:#4A3B33; }
a { color:#1F1E1D; text-decoration:none; border-bottom:0.4pt solid #CC785C; }
ul,ol { margin:0 0 3.2mm 0; padding-left:7mm; }
li { margin:0 0 1.5mm 0; }
table { border-collapse:collapse; width:100%; margin:4mm 0 5mm 0;
  font-family:"Avenir Next","Helvetica Neue",sans-serif; font-size:8.9pt;
  break-inside:avoid; page-break-inside:avoid; }
thead th { text-align:left; font-weight:600; color:#141413; padding:1.9mm 2.4mm 1.9mm 0;
  border-top:1.1pt solid #1F1E1D; border-bottom:0.5pt solid #1F1E1D; }
tbody td { padding:1.7mm 2.4mm 1.7mm 0; border-bottom:0.3pt solid #DCD8CE;
  vertical-align:top; font-variant-numeric:tabular-nums; }
tbody tr:last-child td { border-bottom:1.1pt solid #1F1E1D; }
.abstract { background:#F6F4EE; border-left:2pt solid #CC785C;
  padding:5.5mm 6mm 3.4mm 6mm; margin:0 0 8mm 0; }
.abstract h2 { margin-top:0; font-size:8.6pt; letter-spacing:0.1em;
  text-transform:uppercase; color:#8A6F5E; }
.abstract p { font-size:9.9pt; }
.foot { margin-top:9mm; padding-top:3.5mm; border-top:0.4pt solid #DCD8CE;
  font-family:"Avenir Next","Helvetica Neue",sans-serif; font-size:7.9pt; color:#6B6760; }
"""

_BLOCK_START: Final = re.compile(r"^(#{1,4}\s|\||-\s|\d+\.\s|---$)")
_HEADING: Final = re.compile(r"^(#{1,4})\s+(.*)$")
_SECTION_NUMBER: Final = re.compile(r"^(\d+(?:\.\d+)*)\.?\s+(.*)$")
_TABLE_RULE: Final = re.compile(r"^\|[\s:|-]+\|$")
_ORDERED: Final = re.compile(r"^\d+\.\s")


def inline(text: str) -> str:
    """Return ``text`` with inline markdown converted to HTML and everything else escaped."""
    out = html.escape(text, quote=False)
    out = re.sub(r"`([^`]+)`", r"<code>\1</code>", out)
    out = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", out)
    out = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", out)
    out = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', out)
    out = re.sub(r"(?<![\w/])(https?://[^\s<]+?)(?=[.,)]?(?:\s|$))", r'<a href="\1">\1</a>', out)
    return out


def _heading(level: int, text: str) -> str:
    """Return one heading, with a coloured section number when the text carries one."""
    numbered = _SECTION_NUMBER.match(text)
    if level == 2 and numbered:
        return f'<h2><span class="secno">{numbered.group(1)}</span>{inline(numbered.group(2))}</h2>'
    return f"<h{level}>{inline(text)}</h{level}>"


def _table(lines: list[str], start: int) -> tuple[str, int]:
    """Return the HTML for the table beginning at ``start``, and the line after it."""
    header = [cell.strip() for cell in lines[start].strip().strip("|").split("|")]
    index = start + 2
    rows: list[list[str]] = []
    while index < len(lines) and lines[index].strip().startswith("|"):
        rows.append([cell.strip() for cell in lines[index].strip().strip("|").split("|")])
        index += 1
    parts = ["<table><thead><tr>"]
    parts += [f"<th>{inline(cell)}</th>" for cell in header]
    parts.append("</tr></thead><tbody>")
    for row in rows:
        parts.append("<tr>" + "".join(f"<td>{inline(cell)}</td>" for cell in row) + "</tr>")
    parts.append("</tbody></table>")
    return "".join(parts), index


def _list(lines: list[str], start: int, ordered: bool) -> tuple[str, int]:
    """Return the HTML for the list beginning at ``start``, and the line after it."""
    marker = _ORDERED if ordered else re.compile(r"^- ")
    items: list[str] = []
    index = start
    while index < len(lines) and marker.match(lines[index].strip()):
        buffer = marker.sub("", lines[index].strip())
        index += 1
        while (
            index < len(lines)
            and lines[index].startswith("  ")
            and lines[index].strip()
            and not marker.match(lines[index].strip())
        ):
            buffer += " " + lines[index].strip()
            index += 1
        items.append(buffer)
    tag = "ol" if ordered else "ul"
    body = "".join(f"<li>{inline(item)}</li>" for item in items)
    return f"<{tag}>{body}</{tag}>", index


def convert(markdown: str) -> str:
    """Return ``markdown`` as HTML fragments, one block element per source block."""
    out: list[str] = []
    lines = markdown.split("\n")
    index = 0
    while index < len(lines):
        stripped = lines[index].strip()
        if not stripped or stripped == "---":
            index += 1
            continue
        heading = _HEADING.match(stripped)
        if heading:
            out.append(_heading(len(heading.group(1)), heading.group(2)))
            index += 1
            continue
        is_table = (
            stripped.startswith("|")
            and index + 1 < len(lines)
            and bool(_TABLE_RULE.match(lines[index + 1].strip()))
        )
        if is_table:
            rendered, index = _table(lines, index)
            out.append(rendered)
            continue
        if _ORDERED.match(stripped):
            rendered, index = _list(lines, index, ordered=True)
            out.append(rendered)
            continue
        if stripped.startswith("- "):
            rendered, index = _list(lines, index, ordered=False)
            out.append(rendered)
            continue
        paragraph = [stripped]
        index += 1
        while (
            index < len(lines)
            and lines[index].strip()
            and not _BLOCK_START.match(lines[index].strip())
        ):
            paragraph.append(lines[index].strip())
            index += 1
        out.append(f"<p>{' '.join(paragraph) and inline(' '.join(paragraph))}</p>")
    return "\n".join(out)


def render(markdown: str, author: str, date: str) -> str:
    """Return a complete HTML document for ``markdown``, titled by its first heading."""
    title_match = re.search(r"^#\s+(.*)$", markdown, re.M)
    if title_match is None:
        raise SystemExit("the paper needs a '# Title' heading on its first line")
    title = title_match.group(1)
    body = markdown.split("\n", 1)[1]
    body = re.sub(r"^## Abstract\n", "", body, flags=re.M)
    fragments = convert(body)
    lead = re.search(r"^(.*?)(<h2>)", fragments, re.S)
    if lead is not None:
        abstract = lead.group(1).strip()
        fragments = (
            f'<section class="abstract"><h2>Abstract</h2>{abstract}</section>'
            + fragments[lead.start(2) :]
        )
    return (
        '<!DOCTYPE html><html lang="en-GB"><head><meta charset="utf-8">'
        f"<title>{html.escape(title)}</title><style>{CSS}</style></head>"
        f'<body><div class="wrap"><h1>{html.escape(title)}</h1>'
        f'<p class="byline"><strong>{html.escape(author)}</strong> &nbsp;·&nbsp; PHOS'
        f" &nbsp;·&nbsp; {html.escape(date)}</p>"
        f'<hr class="rule">{fragments}'
        '<p class="foot">PHOS is an independent research project building behavioural'
        " cybersecurity engines for industrial control systems and enterprise estates."
        " There is no company, no product and no customer yet. This report describes"
        " development tier work on a published corpus. It is not a product claim."
        " Corrections are welcome.</p></div></body></html>"
    )


def main() -> int:
    """Read a markdown paper, write the typeset HTML, and print the output path."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=pathlib.Path, help="the paper's markdown")
    parser.add_argument("destination", type=pathlib.Path, help="where to write the HTML")
    parser.add_argument("--author", default="Elijah Agumba", help="byline author")
    parser.add_argument("--date", default="", help="byline date, e.g. '9 December 2026'")
    args = parser.parse_args()
    document = render(args.source.read_text(encoding="utf-8"), args.author, args.date)
    args.destination.write_text(document, encoding="utf-8")
    print(args.destination)
    return 0


if __name__ == "__main__":
    sys.exit(main())
