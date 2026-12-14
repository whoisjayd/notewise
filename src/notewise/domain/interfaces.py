"""Protocols the services depend on. Infrastructure implements them."""

from collections.abc import Callable
from pathlib import Path
from typing import Protocol

from notewise.domain.models import (
    ExportFormat,
    ExportResult,
    ItemStatus,
    Job,
    NoteKind,
    Part,
    Playlist,
    Transcript,
    VideoInfo,
)


# Called between units of slow work; raises to abort a cancelled request.
Checkpoint = Callable[[], None]


def no_checkpoint() -> None:
    """Default checkpoint for callers that cannot be cancelled."""


class TranscriptProvider(Protocol):
    """Fetches metadata and captions from the video site."""

    def fetch_video(self, video_id: str) -> VideoInfo:
        """Return metadata, or raise ``AppError``."""
        ...

    def fetch_transcript(
        self,
        video_id: str,
        language: str | None = None,
        checkpoint: Checkpoint = no_checkpoint,
    ) -> Transcript:
        """Return original-language captions, or the requested language."""
        ...

    def fetch_playlist(self, url: str) -> Playlist:
        """Return the videos of a playlist in order."""
        ...


class Repository(Protocol):
    """Persistent cache and job state."""

    def save_video(self, video: VideoInfo) -> None: ...

    def load_video(self, video_id: str) -> VideoInfo | None: ...

    def save_transcript(self, transcript: Transcript) -> None: ...

    def load_transcript(
        self, video_id: str, language: str | None = None
    ) -> Transcript | None:
        """Return the requested language, else the most recently saved one."""
        ...

    def save_job(self, job: Job) -> None: ...

    def load_job(self, job_id: str) -> Job | None: ...

    def find_job(self, source: str) -> Job | None: ...

    def set_item_status(
        self, job_id: str, video_id: str, status: ItemStatus, error: str = ""
    ) -> None: ...


class NoteStore(Protocol):
    """Writes notes under one output root and nowhere else."""

    def save_part(
        self, video: VideoInfo, part: Part, markdown: str, *, overwrite: bool = False
    ) -> Path:
        """Save one section. Identical content is a no-op."""
        ...

    def read_parts(self, video: VideoInfo) -> dict[int, str]:
        """Return saved sections keyed by part index."""
        ...

    def save_document(
        self,
        video: VideoInfo,
        kind: NoteKind,
        markdown: str,
        *,
        overwrite: bool = False,
    ) -> Path: ...

    def read_document(self, video: VideoInfo, kind: NoteKind) -> str | None: ...

    def export_stem(self, video: VideoInfo, kind: NoteKind) -> Path:
        """Return the export path without its extension, inside the root."""
        ...


class Exporter(Protocol):
    """Renders Markdown to a shareable file."""

    def export(
        self,
        markdown: str,
        *,
        title: str,
        stem: Path,
        fmt: ExportFormat,
    ) -> ExportResult: ...


class TranscriptFileReader(Protocol):
    """Reads a transcript file the user pointed at."""

    def read(self, path: str) -> str:
        """Return the text of a size-capped .srt, .vtt or .txt file."""
        ...
