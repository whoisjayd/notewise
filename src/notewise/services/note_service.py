"""Save note sections and assemble them into the final document."""

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from notewise.domain.errors import AppError, ErrorCode
from notewise.domain.interfaces import NoteStore, Repository
from notewise.domain.models import NoteKind, Part, VideoInfo
from notewise.domain.note_structure import structure_problems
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
# Marks an assembled document that no one has edited, so it may be rebuilt.
DRAFT_MARKER = "<!-- notewise:draft -->"
_SECTION_LEVEL = 2
_COMMENT = re.compile(r"<!--(?:(?!-->).)*-->", re.DOTALL)
_FOOTNOTE = re.compile(r" {0,3}\[\^([^\]\s]+)\]:[ \t]*(.*)")
_FOOTNOTE_REFERENCE = re.compile(r"\[\^([^\]\s]+)\]")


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
            if kind is NoteKind.NOTES:
                self._require_coverage(video)
                if self._notes.read_parts(video):
                    markdown = markdown.replace(DRAFT_MARKER, "").rstrip() + "\n"
                    _require_structure(markdown)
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

    def _require_coverage(self, video: VideoInfo) -> None:
        """Refuse a whole document that would skip parts still being drafted."""
        sections = self._notes.read_parts(video)
        if not sections or self._notes.read_document(video, NoteKind.NOTES):
            return
        missing = _missing(current_parts(self._repository, video), sections)
        if missing:
            raise AppError(
                ErrorCode.INVALID_INPUT,
                f"Parts without a section: {', '.join(map(str, missing))}.",
                hint="Save them, then call finalize_note before saving the document.",
            )

    def finalize_note(
        self, video_id: str, allow_gaps: bool = False, overwrite: bool = False
    ) -> FinalizedNote:
        """Assemble the saved sections into a draft of the final document.

        An earlier draft is replaced. A document that was edited since is kept
        unless ``overwrite`` is set.
        """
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
        document = _assemble(video, parts, sections)
        existing = self._notes.read_document(video, NoteKind.NOTES)
        edited = existing not in (None, document) and DRAFT_MARKER not in str(existing)
        if edited and not overwrite:
            # It may have been edited in place, which no save has checked.
            _require_structure(str(existing))
            raise AppError(
                ErrorCode.OUTPUT_EXISTS,
                "The final document was edited and would be replaced.",
                hint="Keep it, or pass overwrite=true to rebuild it from the parts.",
            )
        path = self._notes.save_document(
            video, NoteKind.NOTES, document, overwrite=True
        )
        return FinalizedNote(video_id, str(path), missing)


def _require_structure(markdown: str) -> None:
    """Refuse an edited chapter that does not follow the template."""
    if problems := structure_problems(markdown):
        raise AppError(
            ErrorCode.INVALID_INPUT,
            f"The chapter does not follow the template: {'; '.join(problems)}.",
            hint="Fix these in the document. The chapter template is in the skill.",
        )


def _check_markdown(markdown: str) -> None:
    if not markdown.strip():
        raise AppError(
            ErrorCode.INVALID_INPUT, "The note is empty.", hint="Pass Markdown text."
        )
    try:
        size = len(markdown.encode())
    except UnicodeEncodeError as error:
        # JSON can carry unpaired surrogates, which no file can.
        raise AppError(
            ErrorCode.INVALID_INPUT,
            "The note is not valid Unicode text.",
            hint="Remove unpaired surrogate characters.",
        ) from error
    if size > MAX_MARKDOWN_BYTES:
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
    """Join the sections into one document.

    A section that opens with a heading brings its own structure; one that does
    not gets the part's title. A section holding only a comment adds nothing:
    its material was covered elsewhere.
    """
    blocks = [f"# {' '.join(video.title.split())}"]
    notes: dict[str, str] = {}
    for part in parts:
        section = sections.get(part.index, "")
        if not _COMMENT.sub("", section).strip():
            continue
        section = _merge_footnotes(section, notes).strip("\n")
        lines = section.splitlines()
        headings = dict(_headings(lines))
        if 0 in headings:
            top = min(headings.values())
            blocks.append(_shift_headings(lines, headings, _SECTION_LEVEL - top))
            continue
        link = timestamp_url(video, part)
        suffix = f" ([{format_timestamp(part.start)}]({link}))" if link else ""
        # Chapter titles come from the uploader: keep each on its heading line.
        blocks.append(f"## {' '.join(part.title.split())}{suffix}")
        blocks.append(_demote_headings(section))
    if notes:
        blocks.append("\n".join(f"[^{label}]: {text}" for text, label in notes.items()))
    blocks.append(DRAFT_MARKER)
    return "\n\n".join(blocks) + "\n"


def _merge_footnotes(section: str, notes: dict[str, str]) -> str:
    """Move footnote definitions into ``notes`` and renumber their references.

    Every section numbers its own footnotes, so labels collide. ``notes`` maps a
    definition to its number across the document, so a repeated source is listed
    once. Fenced code is left alone.
    """
    body: list[str] = []
    definitions: dict[str, list[str]] = {}
    current = ""
    fence = ""
    code: set[int] = set()
    for line in section.splitlines():
        marker = _FENCE.match(line)
        if fence:
            if marker and marker[1].startswith(fence) and not marker[2].strip():
                fence = ""
        elif marker:
            fence, current = marker[1], ""
        elif found := _FOOTNOTE.match(line):
            current = found[1]
            definitions[current] = [found[2]]
            continue
        elif current and line.startswith("    "):
            definitions[current].append(line.strip())
            continue
        else:
            current = ""
            body.append(line)
            continue
        code.add(len(body))
        body.append(line)
    labels = {}
    for old, lines in definitions.items():
        text = " ".join(filter(None, lines))
        labels[old] = notes.setdefault(text, str(len(notes) + 1))

    def renumber(found: re.Match[str]) -> str:
        return f"[^{labels[found[1]]}]" if found[1] in labels else found[0]

    return "\n".join(
        line if number in code else _FOOTNOTE_REFERENCE.sub(renumber, line)
        for number, line in enumerate(body)
    )


def _shift_headings(lines: list[str], headings: Mapping[int, int], shift: int) -> str:
    """Move headings down by ``shift`` levels; never up."""
    for number, level in headings.items():
        if shift > 0:
            marks = "#" * min(level + shift, 6)
            lines[number] = _HEADING.sub(marks, lines[number], count=1)
    return "\n".join(lines)


def _demote_headings(markdown: str) -> str:
    """Push headings below the part heading, leaving fenced code alone."""
    lines = markdown.splitlines()
    headings = dict(_headings(lines))
    shift = _TOP_SECTION_LEVEL - min(headings.values(), default=_TOP_SECTION_LEVEL)
    return _shift_headings(lines, headings, shift)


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
