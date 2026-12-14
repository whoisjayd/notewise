"""Render saved documents to shareable files."""

from collections.abc import Sequence
from dataclasses import dataclass

from notewise.domain.errors import AppError, ErrorCode
from notewise.domain.interfaces import Exporter, NoteStore, Repository
from notewise.domain.models import ExportFormat, NoteKind
from notewise.services.video_service import require_video


@dataclass(frozen=True, slots=True)
class ExportedFile:
    """One written file. ``fmt`` is the format actually produced."""

    path: str
    fmt: ExportFormat
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True)  # no slots: the MCP SDK needs the defaults
class ExportSummary:
    """The files written for one document."""

    video_id: str
    kind: NoteKind
    exports: tuple[ExportedFile, ...]


class ExportService:
    """Exports a saved document."""

    def __init__(
        self, repository: Repository, notes: NoteStore, exporter: Exporter
    ) -> None:
        self._repository = repository
        self._notes = notes
        self._exporter = exporter

    def export_note(
        self,
        video_id: str,
        formats: Sequence[ExportFormat],
        kind: NoteKind = NoteKind.NOTES,
    ) -> ExportSummary:
        """Write the document in each requested format."""
        video = require_video(self._repository, video_id)
        if not formats:
            raise AppError(
                ErrorCode.INVALID_INPUT,
                "No export format given.",
                hint=f"Pass any of: {', '.join(ExportFormat)}.",
            )
        markdown = self._notes.read_document(video, kind)
        if markdown is None:
            step = "finalize_note" if kind is NoteKind.NOTES else "save_note"
            raise AppError(
                ErrorCode.NOT_FOUND,
                f"There is no saved {kind.value} document for this video.",
                hint=f"Call {step} first.",
            )
        stem = self._notes.export_stem(video, kind)
        results = [
            self._exporter.export(markdown, title=video.title, stem=stem, fmt=fmt)
            for fmt in dict.fromkeys(formats)
        ]
        exports = tuple(
            ExportedFile(str(result.path), result.fmt, result.warnings)
            for result in results
        )
        return ExportSummary(video_id, kind, exports)
