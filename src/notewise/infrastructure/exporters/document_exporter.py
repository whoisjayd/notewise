"""The ``Exporter`` implementation: HTML, PDF, DOCX and Anki files."""

from collections.abc import Callable
from pathlib import Path

from notewise.domain.errors import AppError, ErrorCode
from notewise.domain.models import ExportFormat, ExportResult
from notewise.infrastructure.atomic_files import atomic_write
from notewise.infrastructure.exporters.anki_renderer import render_anki
from notewise.infrastructure.exporters.diagram_renderer import render_diagrams
from notewise.infrastructure.exporters.docx_renderer import render_docx
from notewise.infrastructure.exporters.html_renderer import (
    diagram_sources,
    render_document,
)
from notewise.infrastructure.exporters.pdf_renderer import find_browser, print_to_pdf


# Anki imports a plain text file.
_EXTENSIONS = {ExportFormat.ANKI: "anki.txt"}
_NO_BROWSER = "no Edge, Chrome or Chromium was found (NOTEWISE_BROWSER overrides)"


class DocumentExporter:
    """Writes ``stem`` plus the format's extension, replacing earlier exports."""

    def __init__(self, browser_finder: Callable[[], str | None] = find_browser) -> None:
        self._find_browser = browser_finder

    def export(
        self,
        markdown: str,
        *,
        title: str,
        stem: Path,
        fmt: ExportFormat,
    ) -> ExportResult:
        if fmt is ExportFormat.ANKI:
            return _save(stem, fmt, render_anki(markdown, title))
        sources = diagram_sources(markdown)
        if fmt is ExportFormat.DOCX:
            note = ("Diagrams stay as Mermaid code in DOCX.",) if sources else ()
            return _save(stem, fmt, render_docx(markdown, title), *note)
        browser = self._find_browser()
        diagrams, warnings = self._draw(sources, browser)
        page = render_document(markdown, title, diagrams)
        if fmt is ExportFormat.PDF:
            return self._export_pdf(page, stem, browser, warnings)
        return _save(stem, ExportFormat.HTML, page.encode(), *warnings)

    def _draw(
        self, sources: list[str], browser: str | None
    ) -> tuple[dict[str, str], tuple[str, ...]]:
        """Draw the diagrams; what cannot be drawn stays code, with a warning."""
        if not sources:
            return {}, ()
        if not browser:
            return {}, (f"Diagrams not drawn: {_NO_BROWSER}. They stay as code.",)
        try:
            results = render_diagrams(sources, browser)
        except AppError as error:
            return {}, (f"Diagrams not drawn: {error.message}. They stay as code.",)
        drawn = {s: r for s, r in results.items() if isinstance(r, str)}
        problems = [r.message for r in results.values() if isinstance(r, AppError)]
        if not problems:
            return drawn, ()
        count = f"{len(problems)} of {len(results)}"
        return drawn, (
            f"Diagrams not drawn ({count}): {problems[0]}. They stay as code.",
        )

    def _export_pdf(
        self, page: str, stem: Path, browser: str | None, warnings: tuple[str, ...]
    ) -> ExportResult:
        """Write a PDF, or the HTML page with a warning when printing fails."""
        reason = _NO_BROWSER
        if browser:
            try:
                data = print_to_pdf(page, browser)
            except AppError as error:
                reason = error.message
            else:
                return _save(stem, ExportFormat.PDF, data, *warnings)
        warning = (
            f"PDF not created: {reason}. Saved HTML instead; "
            "open it in a browser and print it to PDF."
        )
        return _save(stem, ExportFormat.HTML, page.encode(), *warnings, warning)


def _save(stem: Path, fmt: ExportFormat, data: bytes, *warnings: str) -> ExportResult:
    # Not with_suffix: titles may contain dots.
    path = stem.with_name(f"{stem.name}.{_EXTENSIONS.get(fmt, fmt.value)}")
    try:
        atomic_write(path, data, overwrite=True)
    except OSError as error:
        raise AppError(
            ErrorCode.EXPORT_FAILED,
            f"Could not write {path.name}: {error.strerror}",
            hint="Check the folder exists and the file is not open elsewhere, then retry.",
            retryable=True,
        ) from error
    return ExportResult(path=path, fmt=fmt, warnings=warnings)
