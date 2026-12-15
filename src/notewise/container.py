"""Build the dependencies once, for whichever interface is running."""

from dataclasses import dataclass

from notewise.infrastructure.exporters import DocumentExporter
from notewise.infrastructure.logging_setup import configure_logging
from notewise.infrastructure.note_store import FileNoteStore
from notewise.infrastructure.settings import Settings, load_settings
from notewise.infrastructure.sqlite_repository import SqliteRepository
from notewise.infrastructure.transcript_files import LocalTranscriptReader
from notewise.infrastructure.youtube_client import YouTubeClient
from notewise.services.edit_service import EditService
from notewise.services.export_service import ExportService
from notewise.services.note_service import NoteService
from notewise.services.playlist_service import PlaylistService
from notewise.services.video_service import VideoService


# A new file beside whatever 1.x left in the same folder.
DATABASE_NAME = "state.db"


@dataclass(frozen=True, slots=True)
class Container:
    """The use cases, wired to real infrastructure."""

    settings: Settings
    videos: VideoService
    notes: NoteService
    edits: EditService
    exports: ExportService
    jobs: PlaylistService


def build_container(
    settings: Settings | None = None, *, verbose: bool = False
) -> Container:
    """Configure logging and construct the services."""
    settings = settings or load_settings()
    configure_logging(settings.home, verbose=verbose)
    provider = YouTubeClient(settings.cookie_file, settings.proxy)
    repository = SqliteRepository(settings.home / DATABASE_NAME)
    store = FileNoteStore(settings.output_dir)
    return Container(
        settings=settings,
        videos=VideoService(provider, repository, store, LocalTranscriptReader()),
        notes=NoteService(repository, store),
        edits=EditService(repository, store),
        exports=ExportService(repository, store, DocumentExporter()),
        jobs=PlaylistService(provider, repository, store),
    )
