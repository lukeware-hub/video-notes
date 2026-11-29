#!/usr/bin/env python3
"""Render a video-notes Markdown note to PDF (reportlab) or Word (python-docx).

This is the local fallback used when the Claude Docs connector is not available.
It understands the Markdown subset the notes use: "#" and "##" headings, "- " bullets,
paragraphs, **bold**, [text](url) links and bare URLs.
"""

import argparse
import re
import sys
from pathlib import Path
from xml.sax.saxutils import escape

INLINE = re.compile(
    r"\*\*(?P<bold>.+?)\*\*"
    r"|\[(?P<label>[^\]]+)\]\((?P<href>[^)\s]+)\)"
    r"|(?P<url>https?://[^\s)]+)"
)

# Unicode TrueType fonts to try, as (regular, bold). Built-in Helvetica covers Latin-1 only.
FONT_CANDIDATES = [
    ("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf"),
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
     "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ("/usr/share/fonts/dejavu/DejaVuSans.ttf", "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf"),
    ("/System/Library/Fonts/Supplemental/Arial.ttf",
     "/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
    ("/Library/Fonts/Arial.ttf", "/Library/Fonts/Arial Bold.ttf"),
]


def parse_blocks(markdown: str) -> list[tuple[str, str]]:
    """Split the note into (kind, text) blocks: h1, h2, bullet, p."""
    blocks: list[tuple[str, str]] = []
    paragraph: list[str] = []

    def flush():
        if paragraph:
            blocks.append(("p", " ".join(paragraph)))
            paragraph.clear()

    for raw in markdown.splitlines():
        line = raw.strip()
        if not line:
            flush()
        elif line.startswith("# "):
            flush()
            blocks.append(("h1", line[2:].strip()))
        elif line.startswith("## "):
            flush()
            blocks.append(("h2", line[3:].strip()))
        elif line.startswith(("- ", "* ")):
            flush()
            blocks.append(("bullet", line[2:].strip()))
        else:
            paragraph.append(line)
    flush()
    return blocks


def parse_inline(text: str) -> list[tuple[str, str | None, bool]]:
    """Split text into (text, href, bold) runs."""
    runs: list[tuple[str, str | None, bool]] = []
    position = 0
    for match in INLINE.finditer(text):
        if match.start() > position:
            runs.append((text[position:match.start()], None, False))
        if match.group("bold") is not None:
            runs.append((match.group("bold"), None, True))
        elif match.group("label") is not None:
            runs.append((match.group("label"), match.group("href"), False))
        else:
            runs.append((match.group("url"), match.group("url"), False))
        position = match.end()
    if position < len(text):
        runs.append((text[position:], None, False))
    return runs


def plain(text: str) -> str:
    return "".join(run[0] for run in parse_inline(text))


# --- PDF ----------------------------------------------------------------------

def _register_font() -> tuple[str, str]:
    from reportlab.lib.fonts import addMapping
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    for regular, bold in FONT_CANDIDATES:
        if Path(regular).exists() and Path(bold).exists():
            try:
                pdfmetrics.registerFont(TTFont("NoteSans", regular))
                pdfmetrics.registerFont(TTFont("NoteSans-Bold", bold))
            except Exception:
                continue
            addMapping("NoteSans", 0, 0, "NoteSans")
            addMapping("NoteSans", 1, 0, "NoteSans-Bold")
            addMapping("NoteSans", 0, 1, "NoteSans")
            addMapping("NoteSans", 1, 1, "NoteSans-Bold")
            return "NoteSans", "NoteSans-Bold"
    return "Helvetica", "Helvetica-Bold"


def _pdf_markup(text: str) -> str:
    parts = []
    for chunk, href, bold in parse_inline(text):
        piece = escape(chunk)
        if href:
            piece = f'<link href="{escape(href, {chr(34): "&quot;"})}" color="#1a56db">{piece}</link>'
        if bold:
            piece = f"<b>{piece}</b>"
        parts.append(piece)
    return "".join(parts)


def render_pdf(blocks, output: Path, title: str, paper: str = "a4") -> None:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, LETTER
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.platypus import ListFlowable, ListItem, Paragraph, SimpleDocTemplate, Spacer

    font, bold = _register_font()
    ink = colors.HexColor("#1f2328")
    styles = {
        "h1": ParagraphStyle("h1", fontName=bold, fontSize=20, leading=25, spaceAfter=10,
                             textColor=ink),
        "h2": ParagraphStyle("h2", fontName=bold, fontSize=14, leading=18, spaceBefore=14,
                             spaceAfter=6, textColor=ink),
        "p": ParagraphStyle("p", fontName=font, fontSize=10.5, leading=15, spaceAfter=7,
                            textColor=ink, splitLongWords=True),
        "bullet": ParagraphStyle("bullet", fontName=font, fontSize=10.5, leading=14,
                                 textColor=ink, splitLongWords=True),
    }

    story = []
    bullets = []

    def flush_bullets():
        if bullets:
            story.append(ListFlowable(
                [ListItem(Paragraph(_pdf_markup(b), styles["bullet"]), leftIndent=12)
                 for b in bullets],
                bulletType="bullet", start="\u2022", leftIndent=12, bulletFontName=font))
            story.append(Spacer(1, 6))
            bullets.clear()

    for kind, text in blocks:
        if kind == "bullet":
            bullets.append(text)
            continue
        flush_bullets()
        story.append(Paragraph(_pdf_markup(text), styles[kind]))
    flush_bullets()

    size = A4 if paper == "a4" else LETTER
    doc = SimpleDocTemplate(str(output), pagesize=size, title=title, author="video-notes",
                            leftMargin=2.2 * cm, rightMargin=2.2 * cm,
                            topMargin=2 * cm, bottomMargin=2 * cm)
    doc.build(story)


# --- DOCX ---------------------------------------------------------------------

def _add_hyperlink(paragraph, text: str, href: str, bold: bool = False) -> None:
    from docx.opc.constants import RELATIONSHIP_TYPE
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    rel_id = paragraph.part.relate_to(href, RELATIONSHIP_TYPE.HYPERLINK, is_external=True)
    link = OxmlElement("w:hyperlink")
    link.set(qn("r:id"), rel_id)
    run = OxmlElement("w:r")
    props = OxmlElement("w:rPr")
    color = OxmlElement("w:color")
    color.set(qn("w:val"), "1A56DB")
    underline = OxmlElement("w:u")
    underline.set(qn("w:val"), "single")
    props.extend([color, underline])
    if bold:
        props.append(OxmlElement("w:b"))
    run.append(props)
    text_el = OxmlElement("w:t")
    text_el.text = text
    text_el.set(qn("xml:space"), "preserve")
    run.append(text_el)
    link.append(run)
    paragraph._p.append(link)


def _fill_docx_paragraph(paragraph, text: str) -> None:
    for chunk, href, bold in parse_inline(text):
        if href:
            _add_hyperlink(paragraph, chunk, href, bold)
        else:
            paragraph.add_run(chunk).bold = bold or None


def render_docx(blocks, output: Path, title: str) -> None:
    try:
        import docx
    except ImportError:
        sys.exit("Word output needs python-docx. Install it with: pip install python-docx")

    document = docx.Document()
    document.core_properties.title = title
    document.core_properties.author = "video-notes"
    for kind, text in blocks:
        if kind == "h1":
            document.add_heading(plain(text), level=0)
        elif kind == "h2":
            document.add_heading(plain(text), level=1)
        elif kind == "bullet":
            _fill_docx_paragraph(document.add_paragraph(style="List Bullet"), text)
        else:
            _fill_docx_paragraph(document.add_paragraph(), text)
    document.save(str(output))


# --- CLI ----------------------------------------------------------------------

def render(note: Path, to: str, output: Path | None = None, paper: str = "a4") -> Path:
    note = Path(note)
    output = Path(output) if output else note.with_suffix(f".{to}")
    blocks = parse_blocks(note.read_text(encoding="utf-8"))
    title = next((plain(text) for kind, text in blocks if kind == "h1"), note.stem)
    output.parent.mkdir(parents=True, exist_ok=True)
    if to == "pdf":
        render_pdf(blocks, output, title, paper)
    else:
        render_docx(blocks, output, title)
    return output


def parse_args(argv=None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Render a video-notes Markdown note to PDF or Word.")
    parser.add_argument("note", help="Path of the .md note")
    parser.add_argument("--to", choices=["pdf", "docx"], required=True, help="Output format")
    parser.add_argument("-o", "--output", help="Output path (default: next to the note)")
    parser.add_argument("--paper", choices=["a4", "letter"], default="a4",
                        help="PDF paper size (default: a4)")
    return parser.parse_args(argv)


def main(argv=None) -> None:
    args = parse_args(argv)
    note = Path(args.note)
    if not note.is_file():
        sys.exit(f"Error: note not found: {note}")
    if args.to == "pdf":
        try:
            import reportlab  # noqa: F401
        except ImportError:
            sys.exit("PDF output needs reportlab. Install it with: pip install reportlab")
    output = render(note, args.to, args.output, args.paper)
    print(f"Saved: {output}", file=sys.stderr)
    print(output)


if __name__ == "__main__":
    main()
