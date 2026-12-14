"""In-memory fakes for the service tests."""

import sys
import types
from importlib.util import find_spec
from pathlib import Path

import pytest

from notewise.domain.errors import AppError, ErrorCode
from notewise.domain.interfaces import no_checkpoint
from notewise.domain.models import (
    CaptionSource,
    Chapter,
    Playlist,
    PlaylistEntry,
    Segment,
    Transcript,
    VideoInfo,
)
from notewise.infrastructure.note_store import FileNoteStore
from notewise.infrastructure.sqlite_repository import SqliteRepository


# The real parser is written separately; services only need the name to exist.
if find_spec("notewise.domain.subtitle_parsing") is None:
    _stub = types.ModuleType("notewise.domain.subtitle_parsing")
    _stub.__dict__["parse_subtitles"] = lambda text: ()
    sys.modules[_stub.__name__] = _stub


VIDEO_ID = "abcdefghijk"
OTHER_ID = "lmnopqrstuv"


def make_video(video_id=VIDEO_ID, title="Lecture"):
    return VideoInfo(
        video_id=video_id,
        title=title,
        url=f"https://www.youtube.com/watch?v={video_id}",
        duration=120,
        chapters=(Chapter("Start", 0, 60), Chapter("End", 60, 120)),
        languages=("en", "fr"),
    )


def make_transcript(video_id=VIDEO_ID, language="en"):
    segments = (Segment(0, 5, f"hello {language}"), Segment(75, 5, "bye"))
    return Transcript(video_id, language, CaptionSource.MANUAL, segments)


class FakeProvider:
    def __init__(self):
        self.calls = []
        self.playlist = Playlist(
            "PL0123456789AB",
            "Course",
            (PlaylistEntry(VIDEO_ID, "One"), PlaylistEntry(OTHER_ID, "Two")),
        )

    def fetch_video(self, video_id):
        self.calls.append(("video", video_id))
        return make_video(video_id)

    def fetch_transcript(self, video_id, language=None, checkpoint=no_checkpoint):
        self.calls.append(("transcript", video_id, language))
        return make_transcript(video_id, language or "en")

    def fetch_playlist(self, url):
        self.calls.append(("playlist", url))
        return self.playlist


class FakeRepository:
    def __init__(self):
        self.videos = {}
        self.transcripts = {}
        self.jobs = {}

    def save_video(self, video):
        self.videos[video.video_id] = video

    def load_video(self, video_id):
        return self.videos.get(video_id)

    def save_transcript(self, transcript):
        saved = self.transcripts.setdefault(transcript.video_id, {})
        saved.pop(transcript.language, None)
        saved[transcript.language] = transcript

    def load_transcript(self, video_id, language=None):
        saved = self.transcripts.get(video_id, {})
        if language:
            return saved.get(language)
        return next(reversed(saved.values()), None)

    def save_job(self, job):
        self.jobs[job.job_id] = job

    def load_job(self, job_id):
        return self.jobs.get(job_id)

    def find_job(self, source):
        return next((j for j in self.jobs.values() if j.source == source), None)

    def set_item_status(self, job_id, video_id, status, error=""):
        job = self.jobs[job_id]
        items = tuple(
            type(item)(item.video_id, item.title, status, error)
            if item.video_id == video_id
            else item
            for item in job.items
        )
        self.jobs[job_id] = type(job)(job.job_id, job.source, job.title, items)


class FakeNotes:
    def __init__(self):
        self.parts = {}
        self.documents = {}

    def save_part(self, video, part, markdown, *, overwrite=False):
        saved = self.parts.setdefault(video.video_id, {})
        if saved.get(part.index, markdown) != markdown and not overwrite:
            raise AppError(ErrorCode.OUTPUT_EXISTS, "exists")
        saved[part.index] = markdown
        return Path(video.title) / f"{part.index}.md"

    def read_parts(self, video):
        return dict(self.parts.get(video.video_id, {}))

    def save_document(self, video, kind, markdown, *, overwrite=False):
        key = (video.video_id, kind)
        if self.documents.get(key, markdown) != markdown and not overwrite:
            raise AppError(ErrorCode.OUTPUT_EXISTS, "exists")
        self.documents[key] = markdown
        return Path(f"{video.title}.md")

    def read_document(self, video, kind):
        return self.documents.get((video.video_id, kind))

    def export_stem(self, video, kind):
        return Path(video.title)


@pytest.fixture
def provider():
    return FakeProvider()


@pytest.fixture
def repository():
    return FakeRepository()


@pytest.fixture
def notes():
    return FakeNotes()


@pytest.fixture
def cached(repository):
    """A repository that already holds one video and its transcript."""
    repository.save_video(make_video())
    repository.save_transcript(make_transcript())
    return repository


# The contract tests run each expectation against the fake and the real adapter.
@pytest.fixture(params=["fake", "sqlite"])
def any_repository(request, tmp_path):
    if request.param == "fake":
        return FakeRepository()
    return SqliteRepository(tmp_path / "state.db")


@pytest.fixture(params=["fake", "files"])
def any_notes(request, tmp_path):
    if request.param == "fake":
        return FakeNotes()
    return FileNoteStore(tmp_path / "notes")
