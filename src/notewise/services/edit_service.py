"""Read and change a saved document by section."""

from collections.abc import Sequence
from dataclasses import dataclass

from notewise.domain.errors import AppError, ErrorCode
from notewise.domain.interfaces import NoteStore, Repository
from notewise.domain.markdown_sections import (
    Edit,
    apply_edits,
    read_section,
    sections,
)
from notewise.domain.models import NoteKind, VideoInfo
from notewise.services.note_service import (
    DRAFT_MARKER,
    check_markdown,
    require_structure,
)
from notewise.services.video_service import require_video


# Keeps one page of headings well under what clients truncate.
SECTIONS_PER_PAGE = 100


@dataclass(frozen=True)  # no slots: the MCP SDK needs the defaults
class SectionInfo:
    """One heading of a document."""

    section: int
    level: int
    title: str
    characters: int


@dataclass(frozen=True)  # no slots: the MCP SDK needs the defaults
class NoteView:
    """A document's outline, and the text of one section when asked for."""

    video_id: str
    kind: NoteKind
    path: str
    total_sections: int
    characters: int
    sections: tuple[SectionInfo, ...]
    next_cursor: int | None
    text: str


@dataclass(frozen=True)  # no slots: the MCP SDK needs the defaults
class EditedNote:
    """The document after a batch of edits."""

    video_id: str
    kind: NoteKind
    path: str
    edits: int
    total_sections: int


class EditService:
    """Lets an agent check and correct the finished document."""

    def __init__(self, repository: Repository, notes: NoteStore) -> None:
        self._repository = repository
        self._notes = notes

    def read_note(
        self,
        video_id: str,
        kind: NoteKind = NoteKind.NOTES,
        section: int | None = None,
        cursor: int = 0,
    ) -> NoteView:
        """List the headings, and return one section's text if ``section`` is set.

        Section 0 is the whole document.
        """
        video, document = self._load(video_id, kind)
        found = sections(document)
        if not 0 <= cursor < max(len(found), 1):
            raise AppError(
                ErrorCode.INVALID_INPUT,
                f"There is no item {cursor}.",
                hint="Pass next_cursor from the previous page, or omit cursor.",
            )
        lines = document.splitlines()
        end = cursor + SECTIONS_PER_PAGE
        text = ""
        if section is not None:
            text = read_section(document, section)
        return NoteView(
            video_id=video_id,
            kind=kind,
            path=str(self._path(video, kind)),
            total_sections=len(found),
            characters=len(document),
            sections=tuple(
                SectionInfo(
                    item.index,
                    item.level,
                    item.title,
                    len("\n".join(lines[item.start : item.end])),
                )
                for item in found[cursor:end]
            ),
            next_cursor=end if end < len(found) else None,
            text=text,
        )

    def edit_note(
        self, video_id: str, edits: Sequence[Edit], kind: NoteKind = NoteKind.NOTES
    ) -> EditedNote:
        """Apply the edits together and save the result, keeping a backup.

        Nothing is written unless every edit applies and the notes still follow
        the chapter template. Section numbers are those of the last ``read_note``.
        """
        video, document = self._load(video_id, kind)
        edited = apply_edits(document, edits).replace(DRAFT_MARKER, "").rstrip() + "\n"
        check_markdown(edited)
        if kind is NoteKind.NOTES:
            require_structure(edited)
        path = self._notes.save_document(video, kind, edited, overwrite=True)
        return EditedNote(video_id, kind, str(path), len(edits), len(sections(edited)))

    def _load(self, video_id: str, kind: NoteKind) -> tuple[VideoInfo, str]:
        video = require_video(self._repository, video_id)
        document = self._notes.read_document(video, kind)
        if document is None:
            step = "finalize_note" if kind is NoteKind.NOTES else "save_note"
            raise AppError(
                ErrorCode.NOT_FOUND,
                f"There is no saved {kind.value} document for this video.",
                hint=f"Call {step} first.",
            )
        return video, document

    def _path(self, video: VideoInfo, kind: NoteKind) -> str:
        return f"{self._notes.export_stem(video, kind)}.md"
