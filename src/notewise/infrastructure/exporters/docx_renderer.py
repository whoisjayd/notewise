"""Build a Word document from sanitized HTML.

html2docx downloads the source of every ``img`` tag (``urlopen``, which also reads
local files). The HTML renderer never emits ``img`` and the sanitizer removes it,
so no such tag can reach the converter.
"""

import unicodedata
from collections.abc import Iterator
from io import BytesIO

from docx.document import Document
from docx.oxml.ns import qn
from docx.oxml.parser import OxmlElement
from docx.shared import Pt
from docx.text.paragraph import Paragraph
from html2docx.html2docx import HTML2Docx

from notewise.domain.errors import AppError, ErrorCode
from notewise.infrastructure.exporters.html_renderer import render_body


_MAX_TITLE = 255
_BODY_SIZE = Pt(11)
_CODE_FONT = "Consolas"
# html2docx names a font that does not exist for code runs.
_CONVERTER_CODE_FONT = "Mono"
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
    """Keeps code blocks in their own paragraph with their indentation."""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "pre":
            self.p = None
            self.r = None
        super().handle_starttag(tag, attrs)

    def handle_data(self, data: str) -> None:
        if self.pre:
            self.collapse_space = False
            data = data.rstrip("\n")
        super().handle_data(data)


def render_docx(markdown: str, title: str) -> bytes:
    """Return the DOCX bytes for ``markdown``."""
    body = render_body(markdown, rich=False)
    try:
        converter = _Converter(_safe_title(title))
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
    for table in document.tables:
        table.style = "Table Grid"
    for paragraph in _paragraphs(document):
        _fix_runs(paragraph)
        if _is_right_to_left(paragraph.text):
            _set_right_to_left(paragraph)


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
