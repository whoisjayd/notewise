"""The ``Exporter`` implementation: HTML, PDF and DOCX files."""

from collections.abc import Callable
from pathlib import Path

from notewise.domain.errors import AppError, ErrorCode
from notewise.domain.models import ExportFormat, ExportResult
from notewise.infrastructure.atomic_files import atomic_write
from notewise.infrastructure.exporters.docx_renderer import render_docx
from notewise.infrastructure.exporters.html_renderer import render_document
from notewise.infrastructure.exporters.pdf_renderer import find_browser, print_to_pdf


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
        if fmt is ExportFormat.DOCX:
            return _save(stem, fmt, render_docx(markdown, title))
        page = render_document(markdown, title)
        if fmt is ExportFormat.PDF:
            return self._export_pdf(page, stem)
        return _save(stem, ExportFormat.HTML, page.encode())

    def _export_pdf(self, page: str, stem: Path) -> ExportResult:
        """Write a PDF, or the HTML page with a warning when printing fails."""
        browser = self._find_browser()
        reason = _NO_BROWSER
        if browser:
            try:
                data = print_to_pdf(page, browser)
            except AppError as error:
                reason = error.message
            else:
                return _save(stem, ExportFormat.PDF, data)
        warning = (
            f"PDF not created: {reason}. Saved HTML instead; "
            "open it in a browser and print it to PDF."
        )
        return _save(stem, ExportFormat.HTML, page.encode(), warning)


def _save(stem: Path, fmt: ExportFormat, data: bytes, *warnings: str) -> ExportResult:
    # Not with_suffix: titles may contain dots.
    path = stem.with_name(f"{stem.name}.{fmt.value}")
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
