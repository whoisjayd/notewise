import pytest

from notewise.domain.errors import AppError, ErrorCode
from notewise.domain.models import ExportFormat, ExportResult, NoteKind
from notewise.services.export_service import ExportedFile, ExportService


VIDEO_ID = "abcdefghijk"


class Exporter:
    def export(self, markdown, *, title, stem, fmt):
        return ExportResult(stem.with_suffix(f".{fmt}"), fmt, ("careful",))


@pytest.fixture
def service(cached, notes):
    return ExportService(cached, notes, Exporter())


def test_exports_each_format_once(service, notes):
    notes.documents[(VIDEO_ID, NoteKind.NOTES)] = "# Lecture"

    summary = service.export_note(
        VIDEO_ID, [ExportFormat.HTML, ExportFormat.PDF, ExportFormat.HTML]
    )

    assert summary.exports == (
        ExportedFile("Lecture.html", ExportFormat.HTML, ("careful",)),
        ExportedFile("Lecture.pdf", ExportFormat.PDF, ("careful",)),
    )


@pytest.mark.parametrize(
    ("kind", "step"),
    [(NoteKind.NOTES, "finalize_note"), (NoteKind.QUIZ, "save_note")],
)
def test_export_without_document(service, kind, step):
    with pytest.raises(AppError) as error:
        service.export_note(VIDEO_ID, [ExportFormat.HTML], kind)

    assert step in error.value.hint


def test_export_needs_a_format(service):
    with pytest.raises(AppError) as error:
        service.export_note(VIDEO_ID, [])

    assert error.value.code is ErrorCode.INVALID_INPUT
