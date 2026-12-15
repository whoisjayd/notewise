"""Immutable value objects shared by every layer."""

from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path


class CaptionSource(StrEnum):
    """Where a transcript came from."""

    MANUAL = "manual"
    AUTOMATIC = "automatic"
    IMPORTED = "imported"


class NoteKind(StrEnum):
    """Documents that can be saved for a video."""

    NOTES = "notes"
    QUIZ = "quiz"


class ExportFormat(StrEnum):
    """Supported export targets."""

    HTML = "html"
    PDF = "pdf"
    DOCX = "docx"
    ANKI = "anki"


class ItemStatus(StrEnum):
    """Progress of one video inside a playlist job."""

    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    DONE = "done"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class Segment:
    """One caption line. Times are seconds; untimed text uses zeros."""

    start: float
    duration: float
    text: str


@dataclass(frozen=True, slots=True)
class Chapter:
    """A titled span of a video."""

    title: str
    start: float
    end: float | None = None


@dataclass(frozen=True, slots=True)
class VideoInfo:
    """Video metadata. ``url`` is empty for imported local transcripts."""

    video_id: str
    title: str
    url: str = ""
    duration: float = 0.0
    channel: str = ""
    chapters: tuple[Chapter, ...] = ()
    languages: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Transcript:
    """Caption segments for one video in one language."""

    video_id: str
    language: str
    source: CaptionSource
    segments: tuple[Segment, ...]


@dataclass(frozen=True, slots=True)
class Part:
    """A slice of a transcript small enough for one tool result."""

    index: int
    title: str
    start: float
    end: float
    text: str


@dataclass(frozen=True, slots=True)
class PlaylistEntry:
    """One video listed in a playlist."""

    video_id: str
    title: str


@dataclass(frozen=True, slots=True)
class Playlist:
    """An ordered set of videos."""

    playlist_id: str
    title: str
    entries: tuple[PlaylistEntry, ...]


@dataclass(frozen=True, slots=True)
class JobItem:
    """One video's state inside a job."""

    video_id: str
    title: str
    status: ItemStatus = ItemStatus.PENDING
    error: str = ""


@dataclass(frozen=True, slots=True)
class Job:
    """A resumable checklist. ``source`` is the URL or list it was made from."""

    job_id: str
    source: str
    title: str
    items: tuple[JobItem, ...]


@dataclass(frozen=True, slots=True)
class ExportResult:
    """A written export. ``fmt`` is the format actually produced."""

    path: Path
    fmt: ExportFormat
    warnings: tuple[str, ...] = ()
