"""Render the résumé data as a print-ready PDF.

Why ReportLab
-------------
The project only ships Django and Pillow, so the PDF is produced by a small
pure layout engine instead of a headless browser: no browser, no system
libraries and no subprocess at request time.  ReportLab writes text with the
embedded TrueType font, which is what makes correct Persian output possible.

Persian shaping
---------------
ReportLab draws glyphs in the order it is given, without Arabic joining or
bidirectional reordering.  ``shape_text`` therefore applies
``arabic-reshaper`` (contextual initial/medial/final forms, ZWNJ respected)
followed by ``python-bidi`` (visual order for RTL paragraphs).  The bundled
Vazirmatn font carries the presentation forms, so nothing falls back to a
Latin-only font and no letter is drawn in isolation.

Every string is XML-escaped *after* shaping, so visitor/owner supplied text can
never be interpreted as ReportLab markup.
"""

from __future__ import annotations

import io
from functools import lru_cache, partial
from pathlib import Path
from typing import Sequence
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    HRFlowable,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from .i18n import translate
from .langtools import localize_number
from .resume import Resume, ResumeSection

FONT_DIR = Path(__file__).resolve().parent / "fonts"
REGULAR_FONT = "Vazirmatn"
BOLD_FONT = "Vazirmatn-Bold"

PAGE_WIDTH, PAGE_HEIGHT = A4
MARGIN_X = 19 * mm
MARGIN_TOP = 17 * mm
MARGIN_BOTTOM = 21 * mm

INK = colors.HexColor("#1c1b19")
GOLD = colors.HexColor("#8a6a25")
GOLD_LIGHT = colors.HexColor("#c9a96a")
MUTED = colors.HexColor("#4d4a44")
FAINT = colors.HexColor("#6f6b63")
RULE = colors.HexColor("#ddcfae")


class FontNotAvailable(RuntimeError):
    """Raised when the bundled font is missing instead of silently substituting."""


@lru_cache(maxsize=1)
def register_fonts() -> tuple[str, str]:
    """Register the bundled Persian/Latin font once per worker."""
    regular = FONT_DIR / "Vazirmatn-Regular.ttf"
    bold = FONT_DIR / "Vazirmatn-Bold.ttf"
    for path in (regular, bold):
        if not path.is_file():
            raise FontNotAvailable(f"Résumé font is missing: {path}")
    pdfmetrics.registerFont(TTFont(REGULAR_FONT, str(regular)))
    pdfmetrics.registerFont(TTFont(BOLD_FONT, str(bold)))
    # A registered family keeps <b> in a future paragraph honest.
    pdfmetrics.registerFontFamily(
        REGULAR_FONT, normal=REGULAR_FONT, bold=BOLD_FONT, italic=REGULAR_FONT,
        boldItalic=BOLD_FONT,
    )
    return REGULAR_FONT, BOLD_FONT


@lru_cache(maxsize=4096)
def shape_text(text: str, language: str) -> str:
    """Shape and reorder ``text`` for the renderer.

    Persian (``fa``) text is converted to contextual presentation forms and then
    put into visual order for a right-to-left paragraph.  Latin text is returned
    unchanged; mixed lines keep Latin runs in their own (left-to-right) order.
    """
    value = str(text or "")
    if language != "fa":
        return value
    import arabic_reshaper
    from bidi.algorithm import get_display

    return get_display(arabic_reshaper.reshape(value))


def _flat(text: str) -> str:
    """Collapse newlines/tabs so one logical paragraph stays one PDF line."""
    return " ".join(str(text or "").split())


def _escaped(text: str, language: str) -> str:
    """Shape, then escape: ReportLab would otherwise parse ``<`` as markup."""
    return escape(shape_text(_flat(text), language))


def _ltr_value(text: str) -> str:
    """Keep a Latin value (phone, e-mail, URL) in one left-to-right run.

    A mixed Persian line lets the bidi algorithm regroup the digits of
    ``+98 901 117 5806``; two invisible left-to-right marks pin the value.
    """
    value = str(text or "")
    return f"\u200e{value}\u200e" if value else value


def _styles(rtl: bool) -> dict[str, ParagraphStyle]:
    align = TA_RIGHT if rtl else TA_LEFT
    register_fonts()
    return {
        "name": ParagraphStyle(
            "resume-name", fontName=BOLD_FONT, fontSize=23, leading=27,
            textColor=INK, alignment=align, spaceAfter=1,
        ),
        "headline": ParagraphStyle(
            "resume-headline", fontName=REGULAR_FONT, fontSize=10.5, leading=15,
            textColor=GOLD, alignment=align, spaceAfter=3,
        ),
        "contact": ParagraphStyle(
            "resume-contact", fontName=REGULAR_FONT, fontSize=8.2, leading=12,
            textColor=MUTED, alignment=align,
        ),
        "section": ParagraphStyle(
            "resume-section", fontName=BOLD_FONT, fontSize=9.8, leading=12.5,
            textColor=GOLD, alignment=align, spaceBefore=11, spaceAfter=2,
            keepWithNext=1,
        ),
        "body": ParagraphStyle(
            "resume-body", fontName=REGULAR_FONT, fontSize=9.3, leading=13.8,
            textColor=INK, alignment=align, spaceAfter=1.5,
        ),
        "entry_title": ParagraphStyle(
            "resume-entry-title", fontName=BOLD_FONT, fontSize=9.8, leading=13,
            textColor=INK, alignment=align,
        ),
        "entry_meta": ParagraphStyle(
            "resume-entry-meta", fontName=REGULAR_FONT, fontSize=8.2, leading=11.5,
            textColor=FAINT, alignment=align, spaceAfter=1,
        ),
        "skill_label": ParagraphStyle(
            "resume-skill-label", fontName=BOLD_FONT, fontSize=8.8, leading=12.5,
            textColor=MUTED, alignment=align,
        ),
        "skill_items": ParagraphStyle(
            "resume-skill-items", fontName=REGULAR_FONT, fontSize=9, leading=12.5,
            textColor=INK, alignment=align,
        ),
    }


def _section_heading(section: ResumeSection, styles, language: str) -> list:
    heading = Paragraph(_escaped(section.heading, language), styles["section"])
    rule = HRFlowable(
        width="100%", thickness=0.6, color=GOLD_LIGHT,
        spaceBefore=1, spaceAfter=5,
    )
    return [heading, rule]


def _skills_table(section: ResumeSection, styles, language: str, rtl: bool) -> Table:
    rows = [
        [
            Paragraph(_escaped(group.title, language), styles["skill_label"]),
            Paragraph(_escaped(" · ".join(group.items), language), styles["skill_items"]),
        ]
        for group in section.groups
    ]
    label_width = 34 * mm
    if rtl:
        rows = [[items, label] for label, items in rows]
        widths = [PAGE_WIDTH - MARGIN_X * 2 - label_width, label_width]
    else:
        widths = [label_width, PAGE_WIDTH - MARGIN_X * 2 - label_width]

    table = Table(rows, colWidths=widths, hAlign="RIGHT" if rtl else "LEFT")
    table.setStyle(
        TableStyle(
            [
                # The Table default font is Helvetica; without this the page
                # resources would carry a Latin-only font even though every
                # cell draws with the bundled font.
                ("FONTNAME", (0, 0), (-1, -1), REGULAR_FONT),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 1.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
            ]
        )
    )
    return table


def _entries(section: ResumeSection, styles, language: str) -> list:
    flowables = []
    for entry in section.entries:
        block = []
        if entry.title:
            block.append(Paragraph(_escaped(entry.title, language), styles["entry_title"]))
        if entry.meta:
            block.append(Paragraph(_escaped(entry.meta, language), styles["entry_meta"]))
        for line in entry.lines:
            # The bullet belongs to the shaped string: bidi then puts it at the
            # start of a Persian line (visually the right edge). Appending it
            # after shaping left it stranded at the left margin in RTL.
            block.append(Paragraph(_escaped("• " + line, language), styles["body"]))
        block.append(Spacer(1, 3))
        flowables.append(KeepTogether(block))
    return flowables


def build_story(resume: Resume) -> list:
    """The ordered flowables for ``resume`` (exposed for tests)."""
    styles = _styles(resume.is_rtl)
    language = resume.language
    story: list = [
        Paragraph(_escaped(resume.name, language), styles["name"]),
    ]
    if resume.headline:
        story.append(Paragraph(_escaped(resume.headline, language), styles["headline"]))

    details: list[str] = [
        f"{item.label}: {item.value if not resume.is_rtl else _ltr_value(item.value)}"
        for item in resume.contact
    ]
    if details:
        if resume.is_rtl:
            # One item per line: a wrapped mixed-direction line can leave a
            # Persian label alone on the next line, far from its value.
            for detail in details:
                story.append(Paragraph(_escaped(detail, language), styles["contact"]))
        else:
            story.append(
                Paragraph(_escaped(" · ".join(details), language), styles["contact"])
            )
    # Links form their own line: a Latin URL inside one mixed paragraph would
    # be reordered by bidi as if it belonged to the Persian sentence.
    if resume.links:
        links = " · ".join(f"{item.label}: {item.value}" for item in resume.links)
        story.append(Paragraph(_escaped(links, language), styles["contact"]))

    story.append(
        HRFlowable(
            width="100%", thickness=1.1, color=GOLD,
            spaceBefore=6, spaceAfter=2,
        )
    )
    story.append(Spacer(1, 2))

    for section in resume.sections:
        story.extend(_section_heading(section, styles, language))
        for paragraph in section.paragraphs:
            story.append(Paragraph(_escaped(paragraph, language), styles["body"]))
        if section.groups:
            story.append(_skills_table(section, styles, language, resume.is_rtl))
        story.extend(_entries(section, styles, language))

    return story


class NumberedCanvas(canvas.Canvas):
    """Draws the footer (name + ``Page X of Y``) once the page count is known."""

    def __init__(self, *args, footer_name: str = "", language: str = "en",
                 rtl: bool = False, **kwargs):
        super().__init__(*args, **kwargs)
        self._footer_name = footer_name
        self._language = language
        self._rtl = rtl
        self._saved_pages: list[dict] = []

    def showPage(self):  # noqa: N802 - ReportLab API
        self._saved_pages.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._saved_pages)
        for state in self._saved_pages:
            self.__dict__.update(state)
            self._draw_footer(total)
            super().showPage()
        super().save()

    def _draw_footer(self, total: int) -> None:
        self.saveState()
        width, _height = self._pagesize
        self.setStrokeColor(RULE)
        self.setLineWidth(0.6)
        self.line(MARGIN_X, 14.5 * mm, width - MARGIN_X, 14.5 * mm)

        page_text = translate(
            "resume.page_of",
            self._language,
            page=localize_number(self._pageNumber, self._language),
            total=localize_number(total, self._language),
        )
        self.setFillColor(FAINT)
        self.setFont(REGULAR_FONT, 7.4)
        name = shape_text(_flat(self._footer_name), self._language)
        page = shape_text(page_text, self._language)
        if self._rtl:
            self.drawRightString(width - MARGIN_X, 9.8 * mm, name)
            self.drawString(MARGIN_X, 9.8 * mm, page)
        else:
            self.drawString(MARGIN_X, 9.8 * mm, name)
            self.drawRightString(width - MARGIN_X, 9.8 * mm, page)
        self.restoreState()


def build_resume_pdf(resume: Resume) -> bytes:
    """Return the finished PDF as bytes; nothing is cached, so it is current."""
    register_fonts()
    buffer = io.BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=MARGIN_X,
        rightMargin=MARGIN_X,
        topMargin=MARGIN_TOP,
        bottomMargin=MARGIN_BOTTOM,
        title=f"{resume.name} — {translate('resume.document_title', resume.language)}",
        author=resume.name,
        subject=translate("resume.document_subject", resume.language),
        creator="ARSALAN website",
        keywords=translate("resume.document_keywords", resume.language),
        # The document template seeds every new page with this font; the
        # reportlab default seeds Helvetica, a Latin-only font.
        initialFontName=REGULAR_FONT,
        initialFontSize=9.3,
    )
    document.build(
        build_story(resume),
        canvasmaker=partial(
            NumberedCanvas,
            footer_name=resume.name,
            language=resume.language,
            rtl=resume.is_rtl,
        ),
    )
    return buffer.getvalue()


def text_runs(story: Sequence) -> list[str]:
    """Plain text of every paragraph in a story, including nested flowables.

    Used by the tests to check *what the PDF is asked to draw* (the PDF text
    itself is written with a subsetted font and cannot be grepped).
    """
    found: list[str] = []

    def walk(items) -> None:
        for item in items:
            if isinstance(item, Paragraph):
                found.append(item.text)
            elif isinstance(item, Table):
                for row in item._cellvalues:  # noqa: SLF001 - ReportLab internals
                    walk(row)
            elif isinstance(getattr(item, "_content", None), list):
                walk(item._content)

    walk(story)
    return found
