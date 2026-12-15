"""Look up videos, page through transcripts and import transcript files.

Saved sections are keyed by part index, so once a video has any, the transcript
that numbered them stays the current one: nothing may replace it with a
transcript that would split differently. The current transcript is the one
saved to the repository most recently.
"""

import hashlib
from dataclasses import dataclass

from notewise.domain.errors import AppError, ErrorCode
from notewise.domain.interfaces import (
    Checkpoint,
    NoteStore,
    Repository,
    TranscriptFileReader,
    TranscriptProvider,
    no_checkpoint,
)
from notewise.domain.models import (
    CaptionSource,
    Chapter,
    Part,
    Segment,
    Transcript,
    VideoInfo,
)
from notewise.domain.subtitle_parsing import parse_subtitles
from notewise.domain.transcript_chunking import (
    MAX_PART_BYTES,
    build_parts,
    format_timestamp,
)
from notewise.domain.youtube_urls import parse_reference, watch_url


# Imported files do not declare a language; "und" is the BCP 47 code for that.
IMPORTED_LANGUAGE = "und"
# One page of the outline; about 100 bytes an item keeps it far below client limits.
OUTLINE_ITEMS_PER_PAGE = 50
# How much of the neighbouring parts a page shows.
_EDGE_LINES = 2
_EDGE_CHARS = 300
# A read of several parts stays under the size of a single part.
MAX_READ_BYTES = MAX_PART_BYTES


@dataclass(frozen=True)  # no slots: the MCP SDK needs the defaults
class VideoOverview:
    """What is known about a video and how far its notes have got."""

    video_id: str
    title: str
    url: str
    duration: float
    chapters: tuple[Chapter, ...]
    languages: tuple[str, ...]
    language: str
    part_count: int
    saved_parts: tuple[int, ...]


@dataclass(frozen=True)  # no slots: the MCP SDK needs the defaults
class TranscriptPage:
    """One transcript part and where to go next."""

    video_id: str
    language: str
    part: int
    title: str
    start: float
    end: float
    text: str
    total_parts: int
    next_part: int | None
    url: str
    last_part: int = 0
    # The lines either side of this page, so a section can join its neighbours.
    previous_ending: str = ""
    next_beginning: str = ""


@dataclass(frozen=True)  # no slots: the MCP SDK needs the defaults
class OutlineItem:
    """One part in the outline of a transcript."""

    part: int
    title: str
    start: float
    end: float
    characters: int
    saved: bool


@dataclass(frozen=True)  # no slots: the MCP SDK needs the defaults
class TranscriptOutline:
    """A page of the part list, for planning notes on a long video."""

    video_id: str
    total_parts: int
    saved_count: int
    items: tuple[OutlineItem, ...]
    next_cursor: int | None


def require_video(repository: Repository, video_id: str) -> VideoInfo:
    """Return a cached video, or raise ``AppError``."""
    video = repository.load_video(video_id)
    if video is None:
        raise AppError(
            ErrorCode.NOT_FOUND,
            f"Unknown video: {video_id}",
            hint="Call get_video first, or import_transcript for a transcript file.",
        )
    return video


def require_part(part: int, total: int) -> None:
    """Raise ``AppError`` unless ``part`` is one of ``total`` parts."""
    if not 1 <= part <= total:
        raise AppError(
            ErrorCode.INVALID_INPUT,
            f"There is no part {part}.",
            hint=f"Pass a part from 1 to {total}.",
        )


def current_parts(repository: Repository, video: VideoInfo) -> tuple[Part, ...]:
    """Return the parts that section numbers refer to."""
    transcript = repository.load_transcript(video.video_id)
    if transcript is None:
        raise AppError(
            ErrorCode.NOT_FOUND,
            f"No transcript cached for video: {video.video_id}",
            hint="Call get_video first.",
        )
    return _parts_of(video, transcript)


def timestamp_url(video: VideoInfo, part: Part) -> str:
    """Return a link to where the part starts, or "" when there is nothing to link."""
    # Untimed text carries zero times throughout.
    if not video.url or part.end <= 0:
        return ""
    return f"{watch_url(video.video_id)}&t={int(part.start)}s"


def _parts_of(video: VideoInfo, transcript: Transcript) -> tuple[Part, ...]:
    return build_parts(transcript.segments, video.chapters, title=video.title)


class VideoService:
    """Fetches and caches videos and their transcripts."""

    def __init__(
        self,
        provider: TranscriptProvider,
        repository: Repository,
        notes: NoteStore,
        file_reader: TranscriptFileReader,
    ) -> None:
        self._provider = provider
        self._repository = repository
        self._notes = notes
        self._file_reader = file_reader

    def get_video(
        self,
        url: str,
        language: str | None = None,
        *,
        checkpoint: Checkpoint = no_checkpoint,
    ) -> VideoOverview:
        """Return the overview of a video, fetching what is not cached yet."""
        video_id = parse_reference(url).video_id
        if video_id is None:
            raise AppError(
                ErrorCode.INVALID_INPUT,
                "That is a playlist, not a single video.",
                hint="Use open_job for playlists.",
            )
        video = self._repository.load_video(video_id)
        if video is None:
            video = self._provider.fetch_video(video_id)
            self._repository.save_video(video)
        transcript = self._select_transcript(video, language, checkpoint)
        return self._overview(video, transcript)

    def get_transcript(
        self,
        video_id: str,
        part: int = 1,
        language: str | None = None,
        count: int = 1,
        *,
        checkpoint: Checkpoint = no_checkpoint,
    ) -> TranscriptPage:
        """Return one part of the transcript, or several short ones in a row.

        With ``count`` above 1, the following parts are appended while the text
        stays within one part's size, each under a ``--- part N`` line. The page
        then covers ``part`` to ``last_part``.
        """
        if count < 1:
            raise AppError(
                ErrorCode.INVALID_INPUT,
                "The count must be at least 1.",
                hint="Omit count to read one part.",
            )
        video = require_video(self._repository, video_id)
        transcript = self._select_transcript(video, language, checkpoint)
        parts = _parts_of(video, transcript)
        if not parts:
            raise AppError(
                ErrorCode.NO_CAPTIONS,
                f"The transcript of {video_id} is empty.",
                hint="Import a transcript with import_transcript.",
            )
        require_part(part, len(parts))
        chosen = parts[part - 1]
        last, text = part, chosen.text
        for follower in parts[part : part + count - 1]:
            extra = f"\n\n{_part_marker(follower)}\n{follower.text}"
            if len((text + extra).encode()) > MAX_READ_BYTES:
                break
            last, text = follower.index, text + extra
        return TranscriptPage(
            video_id=video_id,
            language=transcript.language,
            part=chosen.index,
            title=chosen.title,
            start=chosen.start,
            end=parts[last - 1].end,
            text=text,
            total_parts=len(parts),
            next_part=last + 1 if last < len(parts) else None,
            url=timestamp_url(video, chosen),
            last_part=last,
            previous_ending=_edge(parts[part - 2].text, tail=True) if part > 1 else "",
            next_beginning=(
                _edge(parts[last].text, tail=False) if last < len(parts) else ""
            ),
        )

    def get_outline(
        self, video_id: str, cursor: int = 0, language: str | None = None
    ) -> TranscriptOutline:
        """List the parts with their titles and times, so notes can be planned.

        Args:
            video_id: A video from ``get_video`` or ``import_transcript``.
            cursor: Index of the first item to return (0-based).
            language: Caption language, as for ``get_transcript``.
        """
        video = require_video(self._repository, video_id)
        transcript = self._select_transcript(video, language, no_checkpoint)
        parts = _parts_of(video, transcript)
        if not 0 <= cursor < max(len(parts), 1):
            raise AppError(
                ErrorCode.INVALID_INPUT,
                f"There is no item {cursor}.",
                hint="Pass next_cursor from the previous page, or omit cursor.",
            )
        saved = self._notes.read_parts(video)
        end = cursor + OUTLINE_ITEMS_PER_PAGE
        return TranscriptOutline(
            video_id=video_id,
            total_parts=len(parts),
            saved_count=sum(part.index in saved for part in parts),
            items=tuple(
                OutlineItem(
                    part.index,
                    part.title,
                    part.start,
                    part.end,
                    len(part.text),
                    part.index in saved,
                )
                for part in parts[cursor:end]
            ),
            next_cursor=end if end < len(parts) else None,
        )

    def import_transcript(
        self,
        title: str,
        *,
        path: str | None = None,
        text: str | None = None,
        url: str | None = None,
    ) -> VideoOverview:
        """Cache a transcript the user supplied as a file or as pasted text."""
        name = " ".join(_valid_unicode(title).split())
        if not name:
            raise AppError(
                ErrorCode.INVALID_INPUT, "The title is empty.", hint="Pass a title."
            )
        content = _valid_unicode(self._read_source(path, text))
        segments = parse_subtitles(content)
        if not segments:
            raise AppError(
                ErrorCode.INVALID_INPUT,
                "The transcript has no text.",
                hint="Pass SRT, VTT or plain text with content.",
            )
        video_id = _import_id(url, content)
        transcript = Transcript(
            video_id, IMPORTED_LANGUAGE, CaptionSource.IMPORTED, segments
        )
        # Known metadata wins: the title names the files already saved.
        video = self._repository.load_video(video_id)
        if video is None:
            video = _imported_video(video_id, name, segments, linked=bool(url))
            self._repository.save_video(video)
        else:
            self._require_same_numbering(video, transcript)
        self._repository.save_transcript(transcript)
        return self._overview(video, transcript)

    def _select_transcript(
        self, video: VideoInfo, language: str | None, checkpoint: Checkpoint
    ) -> Transcript:
        video_id = video.video_id
        current = self._repository.load_transcript(video_id)
        if current is not None:
            if language in (None, current.language):
                return current
            if self._notes.read_parts(video):
                raise AppError(
                    ErrorCode.INVALID_INPUT,
                    f"Sections are already saved from the '{current.language}' transcript.",
                    hint="Omit language so part numbers keep matching the saved sections.",
                )
        transcript = (
            self._repository.load_transcript(video_id, language) if language else None
        )
        if transcript is None:
            if not video.url:
                raise AppError(
                    ErrorCode.NO_CAPTIONS,
                    f"No such transcript for the imported video {video_id}.",
                    hint="Omit language, or import a transcript in that language.",
                )
            transcript = self._provider.fetch_transcript(video_id, language, checkpoint)
        # Saving again makes this the current transcript.
        self._repository.save_transcript(transcript)
        return transcript

    def _require_same_numbering(self, video: VideoInfo, transcript: Transcript) -> None:
        if not self._notes.read_parts(video):
            return
        current = self._repository.load_transcript(video.video_id)
        if current is not None and _parts_of(video, current) != _parts_of(
            video, transcript
        ):
            raise AppError(
                ErrorCode.INVALID_INPUT,
                "Sections are already saved and this transcript splits differently.",
                hint="Finish the saved notes with finalize_note instead of importing.",
            )

    def _read_source(self, path: str | None, text: str | None) -> str:
        if path is not None and text is None:
            return self._file_reader.read(path)
        if text is not None and path is None:
            return text
        raise AppError(
            ErrorCode.INVALID_INPUT,
            "Pass exactly one of path or text.",
            hint="Use path for a transcript file, text for pasted content.",
        )

    def _overview(self, video: VideoInfo, transcript: Transcript) -> VideoOverview:
        parts = _parts_of(video, transcript)
        saved = self._notes.read_parts(video)
        return VideoOverview(
            video_id=video.video_id,
            title=video.title,
            url=video.url,
            duration=video.duration,
            chapters=video.chapters,
            languages=video.languages,
            language=transcript.language,
            part_count=len(parts),
            saved_parts=tuple(
                sorted(part.index for part in parts if part.index in saved)
            ),
        )


def _edge(text: str, *, tail: bool) -> str:
    """Return the last two lines of ``text``, or its first line, kept short."""
    lines = text.splitlines()
    chosen = "\n".join(lines[-_EDGE_LINES:] if tail else lines[:1])
    return chosen[-_EDGE_CHARS:] if tail else chosen[:_EDGE_CHARS]


def _part_marker(part: Part) -> str:
    return f"--- part {part.index}: {part.title} [{format_timestamp(part.start)}] ---"


def _valid_unicode(value: str) -> str:
    """Replace unpaired surrogates, which cannot be stored or sent."""
    return value.encode(errors="replace").decode()


def _import_id(url: str | None, content: str) -> str:
    if not url:
        digest = hashlib.sha1(content.encode(), usedforsecurity=False).hexdigest()
        return f"local-{digest[:11]}"
    video_id = parse_reference(url).video_id
    if video_id is None:
        raise AppError(
            ErrorCode.INVALID_INPUT,
            "The URL does not name a video.",
            hint="Pass a single video URL, or omit url.",
        )
    return video_id


def _imported_video(
    video_id: str, title: str, segments: tuple[Segment, ...], *, linked: bool
) -> VideoInfo:
    return VideoInfo(
        video_id=video_id,
        title=title,
        url=watch_url(video_id) if linked else "",
        duration=max(segment.start + segment.duration for segment in segments),
    )
