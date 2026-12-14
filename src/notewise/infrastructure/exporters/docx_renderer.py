"""Build a Word document from sanitized HTML.

html2docx downloads the source of every ``img`` tag (``urlopen``, which also reads
local files). The HTML renderer never emits ``img`` and the sanitizer removes it,
so no such tag can reach the converter.
"""

import re
import unicodedata
from collections.abc import Iterator
from io import BytesIO

from docx.document import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml.parser import OxmlElement
from docx.shared import Mm, Pt
from docx.text.paragraph import Paragraph
from html2docx.html2docx import HTML2Docx

from notewise.domain.errors import AppError, ErrorCode
from notewise.infrastructure.exporters.html_renderer import render_body


_MAX_TITLE = 255
_BODY_SIZE = Pt(11)
_CODE_FONT = "Consolas"
# html2docx names a font that does not exist for code runs.
_CONVERTER_CODE_FONT = "Mono"
_BODY_FONT = "Cambria"
_CODE_FILL = "F6F8FA"
_A4 = (Mm(210), Mm(297))
_MARGIN = Mm(20)
# The way back from a footnote; Word has no use for it.
_BACKLINK = re.compile(r'<a [^>]*class="footnote-backref"[^>]*>.*?</a>')
_HEADINGS = frozenset({"h1", "h2", "h3", "h4", "h5", "h6"})
# Schema order: these follow w:shd and, with it, w:bidi inside w:pPr.
_AFTER_SHADING = tuple(
    f"w:{name}"
    for name in (  # noqa: SIM905
        "tabs suppressAutoHyphens kinsoku wordWrap overflowPunct topLinePunct "
        "autoSpaceDE autoSpaceDN bidi adjustRightInd snapToGrid spacing ind "
        "contextualSpacing mirrorIndents suppressOverlap jc textDirection "
        "textAlignment textboxTightWrap outlineLvl divId cnfStyle rPr sectPr "
        "pPrChange"
    ).split()
)
# Schema order: w:bidi must precede all of these inside w:pPr.
_AFTER_BIDI = tuple(
    f"w:{name}"
    for name in (  # noqa: SIM905
        "adjustRightInd snapToGrid spacing ind contextualSpacing mirrorIndents "
        "suppressOverlap jc textDirection textAlignment textboxTightWrap outlineLvl "
        "divId cnfStyle rPr sectPr pPrChange"
    ).split()
)


class _Converter(HTML2Docx):
    """Fixes what html2docx gets wrong for a printed document.

    Code keeps its own paragraph and indentation, each numbered list starts
    again, and link targets are not repeated after their text.
    """

    def __init__(self, title: str) -> None:
        super().__init__(title)
        self._in_heading = False
        self._numbers: list[int | None] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "pre":
            self.p = None
            self.r = None
        super().handle_starttag(tag, attrs)
        if tag == "th":
            self.init_run([("bold", True)])
        elif tag in _HEADINGS:
            self._in_heading = True
        elif tag in {"ol", "ul"}:
            start = dict(attrs).get("start") or "1"
            self._numbers.append(
                self._new_numbering(int(start)) if tag == "ol" else None
            )
        elif tag == "a" and (self.href.startswith("#") or self._in_heading):
            self.href = ""

    def handle_endtag(self, tag: str) -> None:
        super().handle_endtag(tag)
        if tag == "th":
            self.finish_run()
        elif tag in _HEADINGS:
            self._in_heading = False
        elif tag in {"ol", "ul"}:
            self._numbers.pop()

    def handle_data(self, data: str) -> None:
        if self.pre:
            self.collapse_space = False
            data = data.rstrip("\n")
        elif not data.strip() and (self.p is None or self.table is not None):
            # The newlines between table tags would become empty paragraphs
            # after the table, and swallow the next heading.
            return
        if self.href and data.strip() == self.href:
            self.href = ""
        super().handle_data(data)

    def finish_table(self) -> None:
        if self.table is not None:
            table = self.table[0]
            width = _A4[0] - 2 * _MARGIN
            # Word sizes a table by its cells, not by its columns.
            for row in table.rows:
                for cell in row.cells:
                    cell.width = width // len(table.columns)
        super().finish_table()

    def prepare_p(self) -> Paragraph:
        paragraph = super().prepare_p()
        if self._numbers and self._numbers[-1] is not None:
            number = paragraph._p.get_or_add_pPr().get_or_add_numPr()
            number.get_or_add_ilvl().val = 0
            number.get_or_add_numId().val = self._numbers[-1]
        return paragraph

    def _new_numbering(self, start: int) -> int:
        """Return a numbering instance that counts from ``start``."""
        numbering = self.doc.part.numbering_part.element
        style = self.doc.styles["List Number"].element
        base = numbering.num_having_numId(style.pPr.numPr.numId.val)
        instance = numbering.add_num(base.abstractNumId.val)
        instance.add_lvlOverride(ilvl=0).add_startOverride(start)
        return instance.numId


def render_docx(markdown: str, title: str) -> bytes:
    """Return the DOCX bytes for ``markdown``."""
    body = _BACKLINK.sub("", render_body(markdown, rich=False))
    try:
        converter = _Converter(_safe_title(title))
        _set_up_page(converter.doc)
        converter.feed(body.strip())
        _polish(converter.doc)
        buffer = BytesIO()
        converter.doc.save(buffer)
    except Exception as error:
        raise AppError(
            ErrorCode.EXPORT_FAILED,
            f"Could not build the Word document ({type(error).__name__}).",
            hint="Export to HTML instead.",
        ) from error
    return buffer.getvalue()


def _safe_title(title: str) -> str:
    """Fit a title into the document properties."""
    printable = "".join(char for char in title if char.isprintable())
    return printable[:_MAX_TITLE]


def _polish(document: Document) -> None:
    normal = document.styles["Normal"]
    normal.font.size = _BODY_SIZE
    normal.font.name = _BODY_FONT
    for table in document.tables:
        table.style = "Table Grid"
    for paragraph in _paragraphs(document):
        _fix_runs(paragraph)
        if _is_code_block(paragraph):
            _shade(paragraph)
        if _is_right_to_left(paragraph.text):
            _set_right_to_left(paragraph)


def _set_up_page(document: Document) -> None:
    """A4 with page numbers, set first so that tables can be sized to the page."""
    section = document.sections[0]
    section.page_width, section.page_height = _A4
    section.left_margin = section.right_margin = _MARGIN
    section.top_margin = section.bottom_margin = _MARGIN
    _number_pages(section.footer.paragraphs[0])
    for level in (1, 2, 3):
        document.styles[f"Heading {level}"].paragraph_format.space_before = Pt(14)


def _number_pages(footer: Paragraph) -> None:
    """Put the page number, a field Word fills in, in the middle of the footer."""
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), "PAGE")
    footer._p.append(field)


def _paragraphs(document: Document) -> Iterator[Paragraph]:
    yield from document.paragraphs
    for table in document.tables:
        for row in table.rows:
            for cell in row.cells:
                yield from cell.paragraphs


def _fix_runs(paragraph: Paragraph) -> None:
    for run in paragraph.runs:
        if "\n" in run.text:
            # Assigning text turns newlines into line breaks; add_text does not.
            run.text = run.text
        if run.font.name == _CONVERTER_CODE_FONT:
            run.font.name = _CODE_FONT


def _is_code_block(paragraph: Paragraph) -> bool:
    """Tell a block of code from prose that merely mentions some."""
    runs = [run for run in paragraph.runs if run.text.strip()]
    return (
        bool(runs)
        and paragraph.style is not None
        and paragraph.style.name == "Normal"
        and all(run.font.name == _CODE_FONT for run in runs)
    )


def _shade(paragraph: Paragraph) -> None:
    shading = OxmlElement("w:shd")
    shading.set(qn("w:val"), "clear")
    shading.set(qn("w:fill"), _CODE_FILL)
    paragraph._p.get_or_add_pPr().insert_element_before(shading, *_AFTER_SHADING)


def _is_right_to_left(text: str) -> bool:
    for char in text:
        direction = unicodedata.bidirectional(char)
        if direction in {"L", "R", "AL"}:
            return direction != "L"
    return False


def _set_right_to_left(paragraph: Paragraph) -> None:
    properties = paragraph._p.get_or_add_pPr()
    if properties.find(qn("w:bidi")) is None:
        properties.insert_element_before(OxmlElement("w:bidi"), *_AFTER_BIDI)
    for run in paragraph.runs:
        run.font.rtl = True
