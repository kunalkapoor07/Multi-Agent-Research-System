"""Build downloadable, paginated reports without server-side temporary files."""

import re
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

from markdown_it import MarkdownIt
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle, XPreformatted

from citations import _url_key

_FONTS = Path(__file__).with_name("fonts")
_markdown = MarkdownIt("commonmark").enable(["table", "strikethrough"])

INK = colors.HexColor("#1c2733")
MUTED = colors.HexColor("#5b6876")
RULE = colors.HexColor("#cfd7df")
SHADE = colors.HexColor("#f1f4f7")
LINK = "#15549a"

LIST_INDENT = 14
MAX_INDENT_LEVELS = 6  # Deeper nesting would leave no room for text.
CODE_LINE_LENGTH = 88
_BREAK_TAG = re.compile(r"<br\s*/?>", re.IGNORECASE)
_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")


@lru_cache(maxsize=1)
def _register_fonts() -> frozenset:
    """Register the bundled fonts and return the characters the main one can draw."""
    variants = {"Report": "Regular", "Report-Bold": "Bold", "Report-Italic": "Italic", "Report-BoldItalic": "BoldItalic"}
    for name, variant in variants.items():
        pdfmetrics.registerFont(TTFont(name, _FONTS / f"LiberationSans-{variant}.ttf"))
    pdfmetrics.registerFontFamily("Report", *variants)
    pdfmetrics.registerFont(TTFont("Report-Fallback", _FONTS / "DejaVuSans.ttf"))
    pdfmetrics.registerFont(TTFont("Report-Mono", _FONTS / "DejaVuSansMono.ttf"))
    drawable = set(pdfmetrics.getFont("Report-Bold").face.charToGlyph)
    for name in variants:
        drawable &= set(pdfmetrics.getFont(name).face.charToGlyph)
    return frozenset(drawable)


@lru_cache(maxsize=1)
def _styles() -> dict:
    body = ParagraphStyle(
        "body", fontName="Report", fontSize=10.5, leading=15.5, textColor=INK, spaceAfter=7,
        allowWidows=0, allowOrphans=0,
    )

    def heading(level, size, before, after):
        return ParagraphStyle(
            f"h{level}", parent=body, fontName="Report-Bold", fontSize=size, leading=size * 1.25,
            spaceBefore=before, spaceAfter=after, keepWithNext=1,
        )

    return {
        "body": body,
        "h1": heading(1, 21, 0, 12),
        "h2": heading(2, 15.5, 14, 7),
        "h3": heading(3, 12.5, 10, 5),
        "h4": heading(4, 11, 8, 4),
        "item": ParagraphStyle("item", parent=body, spaceAfter=4),
        "quote": ParagraphStyle("quote", parent=body, textColor=MUTED),
        "cell": ParagraphStyle("cell", parent=body, fontSize=9, leading=12.5, spaceAfter=0),
        "head": ParagraphStyle("head", parent=body, fontName="Report-Bold", fontSize=9, leading=12.5, spaceAfter=0),
        "code": ParagraphStyle(
            "code", parent=body, fontName="Report-Mono", fontSize=8, leading=11, backColor=SHADE,
            borderPadding=5, spaceBefore=6, spaceAfter=12,
        ),
    }


def _text(value: str) -> str:
    """Escape text for a Paragraph, switching font for characters the main one lacks."""
    drawable = _register_fonts()
    parts = []
    missing = False
    for char in _CONTROL.sub("", value):
        if (ord(char) not in drawable) != missing:
            missing = not missing
            parts.append("<font name='Report-Fallback'>" if missing else "</font>")
        parts.append(escape(char))
    if missing:
        parts.append("</font>")
    return "".join(parts)


def _inline(token) -> str:
    """Turn one inline Markdown token into Paragraph markup."""
    tags = {"strong": "b", "em": "i", "s": "strike"}
    parts = []
    links = []
    for child in token.children or ():
        kind = child.type
        if kind == "link_open":
            url = child.attrGet("href") or ""
            links.append(_url_key(url) is not None)
            if links[-1]:
                parts.append(f"<link href={quoteattr(url)} color='{LINK}'>")
        elif kind == "link_close":
            if links.pop():
                parts.append("</link>")
        elif kind.endswith(("_open", "_close")):
            name = tags[kind.rsplit("_", 1)[0]]
            parts.append(f"<{name}>" if kind.endswith("_open") else f"</{name}>")
        elif kind == "code_inline":
            parts.append(f"<font backColor='#e9edf1'>{_text(child.content)}</font>")
        elif kind == "softbreak":
            parts.append(" ")
        elif kind == "hardbreak" or (kind == "html_inline" and _BREAK_TAG.fullmatch(child.content)):
            parts.append("<br/>")
        else:  # Text, raw HTML and image descriptions are all shown as plain text.
            parts.append(_text(child.content))
    return "".join(parts)


def _code_lines(code: str) -> str:
    """Escape a code block, breaking the lines that are wider than the page."""
    lines = []
    for line in _CONTROL.sub("", code.expandtabs(4)).rstrip("\n").split("\n"):
        lines.extend(line[i:i + CODE_LINE_LENGTH] for i in range(0, max(len(line), 1), CODE_LINE_LENGTH))
    return escape("\n".join(lines))


def _is_lead_in(tokens: list, index: int) -> bool:
    """Tell whether a paragraph introduces the list or table after it."""
    # A paragraph is three tokens: its opening, its text and its closing.
    return index + 3 < len(tokens) and tokens[index + 3].type in ("bullet_list_open", "ordered_list_open", "table_open")


def _table(tokens: list, width: float) -> Table:
    """Lay out table cells, giving wordier columns more of the page."""
    styles = _styles()
    alignments = {"text-align:right": TA_RIGHT, "text-align:center": TA_CENTER}
    padding = 12
    rows = []
    weights = []
    minimums = []  # Room for each column's longest word, so words stay whole.
    for index, token in enumerate(tokens):
        if token.type == "tr_open":
            rows.append([])
        elif token.type in ("th_open", "td_open"):
            style = styles["head" if token.type == "th_open" else "cell"]
            if (alignment := alignments.get(token.attrGet("style"))) is not None:
                style = ParagraphStyle("aligned", parent=style, alignment=alignment)
            cell = Paragraph(_inline(tokens[index + 1]), style)
            column = len(rows[-1])
            rows[-1].append(cell)
            if len(rows) == 1:
                weights.append(0)
                minimums.append(0)
            # The square root keeps one long cell from starving the other columns.
            weights[column] = max(weights[column], len(cell.getPlainText()) ** 0.5, 3)
            minimums[column] = max(minimums[column], cell.minWidth() + padding + 1)
    # A long unbroken word such as a URL may not claim more than an equal share.
    minimums = [min(minimum, width / len(minimums)) for minimum in minimums]
    spare = width - sum(minimums)
    table = Table(
        rows, colWidths=[low + spare * weight / sum(weights) for low, weight in zip(minimums, weights)],
        repeatRows=1, splitInRow=1, spaceBefore=4, spaceAfter=10,
    )
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), SHADE),
        ("LINEBELOW", (0, 0), (-1, -1), 0.5, RULE),
        ("LINEABOVE", (0, 0), (-1, 0), 0.5, RULE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), padding / 2),
        ("RIGHTPADDING", (0, 0), (-1, -1), padding / 2),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    return table


def _story(report: str, width: float) -> list:
    """Convert the Markdown report into a list of page elements."""
    styles = _styles()
    tokens = _markdown.parse(report)
    content = []
    lists = []  # One [next number or None] entry per open list.
    marker = None  # Bullet or number waiting for the first paragraph of its item.
    quotes = 0
    index = 0
    while index < len(tokens):
        token = tokens[index]
        kind = token.type
        if kind == "table_open":
            end = next(i for i in range(index, len(tokens)) if tokens[i].type == "table_close")
            content.append(_table(tokens[index:end], width))
            index = end
        elif kind in ("bullet_list_open", "ordered_list_open"):
            start = token.attrGet("start")
            lists.append([None if kind == "bullet_list_open" else int(1 if start is None else start)])
        elif kind in ("bullet_list_close", "ordered_list_close"):
            lists.pop()
            if not lists:
                content.append(Spacer(1, 4))
        elif kind == "list_item_open":
            number = lists[-1][0]
            marker = "•" if number is None else f"{number}."
            if number is not None:
                lists[-1][0] += 1
        elif kind == "list_item_close":
            marker = None
        elif kind == "blockquote_open":
            quotes += 1
        elif kind == "blockquote_close":
            quotes -= 1
        elif kind == "heading_open":
            level = min(int(token.tag[1]), 4)
            content.append(Paragraph(_inline(tokens[index + 1]), styles[f"h{level}"]))
            index += 2
        elif kind == "paragraph_open":
            base = styles["quote" if quotes else "item" if lists else "body"]
            wide = lists and lists[-1][0] is not None
            step = LIST_INDENT + (6 if wide else 0)
            depth = min(len(lists) + quotes, MAX_INDENT_LEVELS)
            indent = max(0, depth - 1) * LIST_INDENT + (step if depth else 0)
            style = ParagraphStyle(
                "block", parent=base, leftIndent=indent, bulletIndent=indent - step + 2 if depth else 0,
                bulletFontName="Report", bulletFontSize=base.fontSize,
                keepWithNext=int(not lists and _is_lead_in(tokens, index)),
            )
            content.append(Paragraph(_inline(tokens[index + 1]), style, bulletText=marker))
            marker = None
            index += 2
        elif kind in ("fence", "code_block"):
            content.append(XPreformatted(_code_lines(token.content), styles["code"]))
        elif kind == "hr":
            content.append(HRFlowable(width="100%", color=RULE, spaceBefore=6, spaceAfter=10))
        elif kind == "html_block":
            content.append(Paragraph(_text(token.content.strip()), styles["body"]))
        index += 1
    return content


def _page_footer(canvas, document):
    canvas.saveState()
    canvas.setFont("Report", 8)
    canvas.setFillColor(MUTED)
    canvas.drawString(document.leftMargin + 6, 11 * mm, "ResearchMind report")
    canvas.drawRightString(A4[0] - document.rightMargin - 6, 11 * mm, f"Page {document.page}")
    canvas.restoreState()


@lru_cache(maxsize=16)
def report_pdf(report: str) -> bytes:
    """Render the Markdown report as a formatted PDF with clickable citations."""
    _register_fonts()
    output = BytesIO()
    document = SimpleDocTemplate(
        output, pagesize=A4, title="ResearchMind report",
        leftMargin=20 * mm, rightMargin=20 * mm, topMargin=18 * mm, bottomMargin=20 * mm,
    )
    # The page frame adds 6 points of padding on each side.
    document.build(_story(report, document.width - 12), onFirstPage=_page_footer, onLaterPages=_page_footer)
    return output.getvalue()
