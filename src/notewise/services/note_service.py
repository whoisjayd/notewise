"""Save note sections and assemble them into the final document."""

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from notewise.domain.errors import AppError, ErrorCode
from notewise.domain.interfaces import NoteStore, Repository
from notewise.domain.models import NoteKind, Part, VideoInfo
from notewise.domain.transcript_chunking import format_timestamp
from notewise.services.video_service import (
    current_parts,
    require_video,
    timestamp_url,
)


MAX_MARKDOWN_BYTES = 500 * 1024
# The title is H1 and part headings are H2, so section headings start here.
_TOP_SECTION_LEVEL = 3
_HEADING = re.compile(r" {0,3}(#{1,6})(?=\s|$)")
_FENCE = re.compile(r" {0,3}(`{3,}|~{3,})(.*)")


@dataclass(frozen=True)  # no slots: the MCP SDK needs the defaults
class SavedNote:
    """A written note. ``part`` is None for a whole document."""

    video_id: str
    kind: NoteKind
    part: int | None
    path: str
    missing_parts: tuple[int, ...] = ()


@dataclass(frozen=True)  # no slots: the MCP SDK needs the defaults
class FinalizedNote:
    """The assembled document and the parts it does not cover."""

    video_id: str
    path: str
    missing_parts: tuple[int, ...]


class NoteService:
    """Validates and stores what the agent writes."""

    def __init__(self, repository: Repository, notes: NoteStore) -> None:
        self._repository = repository
        self._notes = notes

    def save_note(
        self,
        video_id: str,
        markdown: str,
        kind: NoteKind = NoteKind.NOTES,
        part: int | None = None,
        overwrite: bool = False,
    ) -> SavedNote:
        """Save one section when ``part`` is given, else a whole document."""
        video = require_video(self._repository, video_id)
        _check_markdown(markdown)
        if part is None:
            path = self._notes.save_document(video, kind, markdown, overwrite=overwrite)
            return SavedNote(video_id, kind, None, str(path))
        if kind is not NoteKind.NOTES:
            raise AppError(
                ErrorCode.INVALID_INPUT,
                f"A {kind.value} cannot be saved in parts.",
                hint="Omit part and pass the whole document.",
            )
        parts = current_parts(self._repository, video)
        if not 1 <= part <= len(parts):
            raise AppError(
                ErrorCode.INVALID_INPUT,
                f"There is no part {part}.",
                hint=f"Pass a part from 1 to {len(parts)}.",
            )
        path = self._notes.save_part(
            video, parts[part - 1], markdown, overwrite=overwrite
        )
        missing = _missing(parts, self._notes.read_parts(video))
        return SavedNote(video_id, kind, part, str(path), missing)

    def finalize_note(self, video_id: str, allow_gaps: bool = False) -> FinalizedNote:
        """Assemble the saved sections, replacing any earlier final document."""
        video = require_video(self._repository, video_id)
        parts = current_parts(self._repository, video)
        sections = self._notes.read_parts(video)
        missing = _missing(parts, sections)
        if len(missing) == len(parts):
            raise AppError(
                ErrorCode.NOT_FOUND,
                "No sections are saved for this video.",
                hint="Call save_note with a part number first.",
            )
        if missing and not allow_gaps:
            numbers = ", ".join(map(str, missing))
            raise AppError(
                ErrorCode.INVALID_INPUT,
                f"Parts without a section: {numbers}.",
                hint="Save them with save_note, or pass allow_gaps=true.",
            )
        path = self._notes.save_document(
            video, NoteKind.NOTES, _assemble(video, parts, sections), overwrite=True
        )
        return FinalizedNote(video_id, str(path), missing)


def _check_markdown(markdown: str) -> None:
    if not markdown.strip():
        raise AppError(
            ErrorCode.INVALID_INPUT, "The note is empty.", hint="Pass Markdown text."
        )
    if len(markdown.encode()) > MAX_MARKDOWN_BYTES:
        raise AppError(
            ErrorCode.INVALID_INPUT,
            f"The note is larger than {MAX_MARKDOWN_BYTES // 1024} KB.",
            hint="Shorten it, or save it part by part.",
        )


def _missing(parts: Sequence[Part], sections: Mapping[int, str]) -> tuple[int, ...]:
    return tuple(part.index for part in parts if part.index not in sections)


def _assemble(
    video: VideoInfo, parts: Sequence[Part], sections: Mapping[int, str]
) -> str:
    blocks = [f"# {' '.join(video.title.split())}"]
    for part in parts:
        if part.index not in sections:
            continue
        link = timestamp_url(video, part)
        suffix = f" ([{format_timestamp(part.start)}]({link}))" if link else ""
        blocks.append(f"## {part.title}{suffix}")
        blocks.append(_demote_headings(sections[part.index]).strip("\n"))
    return "\n\n".join(blocks) + "\n"


def _demote_headings(markdown: str) -> str:
    """Push headings below the part heading, leaving fenced code alone."""
    lines = markdown.splitlines()
    headings = dict(_headings(lines))
    shift = _TOP_SECTION_LEVEL - min(headings.values(), default=_TOP_SECTION_LEVEL)
    if shift <= 0:
        return markdown
    for number, level in headings.items():
        marks = "#" * min(level + shift, 6)
        lines[number] = _HEADING.sub(marks, lines[number], count=1)
    return "\n".join(lines)


def _headings(lines: Sequence[str]) -> list[tuple[int, int]]:
    """Return (line number, level) for each heading outside fenced code."""
    found: list[tuple[int, int]] = []
    fence = ""
    for number, line in enumerate(lines):
        marker = _FENCE.match(line)
        if fence:
            if marker and marker[1].startswith(fence) and not marker[2].strip():
                fence = ""
        elif marker:
            fence = marker[1]
        elif heading := _HEADING.match(line):
            found.append((number, len(heading[1])))
    return found
