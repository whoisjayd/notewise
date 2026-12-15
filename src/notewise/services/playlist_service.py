"""Resumable checklists over a playlist or a list of videos."""

import hashlib
from dataclasses import dataclass

from notewise.domain.errors import AppError, ErrorCode
from notewise.domain.interfaces import NoteStore, Repository, TranscriptProvider
from notewise.domain.models import ItemStatus, Job, JobItem, NoteKind, VideoInfo
from notewise.domain.youtube_urls import parse_reference, playlist_url, watch_url


# Keeps one page of items well under what clients truncate.
ITEMS_PER_PAGE = 50
_MAX_REASON = 500


@dataclass(frozen=True)  # no slots: the MCP SDK needs the defaults
class JobOverview:
    """A job as it stands on disk, with the next step."""

    job_id: str
    source: str
    title: str
    items: tuple[JobItem, ...]
    total: int
    pending: int
    in_progress: int
    done: int
    failed: int
    next_video_id: str | None
    next_action: str
    next_cursor: int | None


@dataclass(frozen=True, slots=True)
class _Listing:
    source: str
    title: str
    videos: dict[str, str]


class PlaylistService:
    """Opens jobs and reports their progress."""

    def __init__(
        self,
        provider: TranscriptProvider,
        repository: Repository,
        notes: NoteStore,
    ) -> None:
        self._provider = provider
        self._repository = repository
        self._notes = notes

    def open_job(self, source: str) -> JobOverview:
        """Start a job, or resume the one made from the same source."""
        listing = self._listing(source)
        existing = self._repository.find_job(listing.source)
        items = existing.items if existing else ()
        known = {item.video_id for item in items}
        added = tuple(
            JobItem(video_id, title)
            for video_id, title in listing.videos.items()
            if video_id not in known
        )
        job = Job(
            job_id=existing.job_id if existing else _job_id(listing.source),
            source=listing.source,
            title=listing.title,
            items=items + added,
        )
        if existing is None or added:
            self._repository.save_job(job)
        return self._refresh(job)

    def get_job(self, job_id: str, cursor: int = 0) -> JobOverview:
        """Return the job with statuses taken from the saved notes.

        Counts cover every item; ``items`` is the page starting at ``cursor``.
        """
        job = self._load(job_id)
        if not 0 <= cursor < max(len(job.items), 1):
            raise AppError(
                ErrorCode.INVALID_INPUT,
                f"There is no item {cursor}.",
                hint="Pass next_cursor from the previous result, or omit cursor.",
            )
        return self._refresh(job, cursor, persist=False)

    def mark_failed(self, job_id: str, video_id: str, reason: str) -> JobOverview:
        """Record that a video cannot be done, so the job moves past it."""
        job = self._load(job_id)
        if all(item.video_id != video_id for item in job.items):
            raise AppError(
                ErrorCode.NOT_FOUND,
                f"The job has no video {video_id}.",
                hint="Call get_job to list its videos.",
            )
        error = " ".join(reason.split())[:_MAX_REASON]
        self._repository.set_item_status(job_id, video_id, ItemStatus.FAILED, error)
        return self._refresh(self._load(job_id))

    def _load(self, job_id: str) -> Job:
        job = self._repository.load_job(job_id)
        if job is None:
            raise AppError(
                ErrorCode.NOT_FOUND,
                f"Unknown job: {job_id}",
                hint="Call open_job with the playlist or video URLs.",
            )
        return job

    def _listing(self, source: str) -> _Listing:
        lines = [line.strip() for line in source.splitlines() if line.strip()]
        if not lines:
            raise AppError(
                ErrorCode.INVALID_INPUT,
                "The source is empty.",
                hint="Pass a playlist URL, or one video URL per line.",
            )
        playlist_id = parse_reference(lines[0]).playlist_id
        if len(lines) == 1 and playlist_id:
            return self._playlist_listing(playlist_url(playlist_id))
        return self._batch_listing(lines)

    def _playlist_listing(self, url: str) -> _Listing:
        playlist = self._provider.fetch_playlist(url)
        if not playlist.entries:
            raise AppError(
                ErrorCode.UNAVAILABLE,
                "The playlist has no videos.",
                hint="Check that it is public or unlisted.",
            )
        videos = {entry.video_id: entry.title for entry in playlist.entries}
        return _Listing(url, playlist.title, videos)

    def _batch_listing(self, lines: list[str]) -> _Listing:
        videos: dict[str, str] = {}
        for line in lines:
            video_id = parse_reference(line).video_id
            if video_id is None:
                raise AppError(
                    ErrorCode.INVALID_INPUT,
                    f"Not a single video: {line[:200]}",
                    hint="Open a playlist on its own, not inside a list.",
                )
            video = self._repository.load_video(video_id)
            videos[video_id] = video.title if video else video_id
        source = "\n".join(map(watch_url, videos))
        return _Listing(source, f"{len(videos)} videos", videos)

    def _refresh(
        self, job: Job, cursor: int = 0, *, persist: bool = True
    ) -> JobOverview:
        """Build the overview. ``persist`` off keeps it read-only, as ``get_job`` is."""
        items = tuple(
            self._refresh_item(job.job_id, item, persist) for item in job.items
        )
        counts = {
            status: sum(item.status is status for item in items)
            for status in ItemStatus
        }
        next_item = _next_item(items)
        end = cursor + ITEMS_PER_PAGE
        return JobOverview(
            job_id=job.job_id,
            source=job.source,
            title=job.title,
            items=items[cursor:end],
            total=len(items),
            pending=counts[ItemStatus.PENDING],
            in_progress=counts[ItemStatus.IN_PROGRESS],
            done=counts[ItemStatus.DONE],
            failed=counts[ItemStatus.FAILED],
            next_video_id=next_item.video_id if next_item else None,
            next_action=_next_action(next_item, counts[ItemStatus.FAILED]),
            next_cursor=end if end < len(items) else None,
        )

    def _refresh_item(self, job_id: str, item: JobItem, persist: bool) -> JobItem:
        video = self._repository.load_video(item.video_id)
        status = self._status(video, item.status)
        error = item.error if status is ItemStatus.FAILED else ""
        if persist and status is not item.status:
            self._repository.set_item_status(job_id, item.video_id, status, error)
        title = video.title if video else item.title
        return JobItem(item.video_id, title, status, error)

    def _status(self, video: VideoInfo | None, stored: ItemStatus) -> ItemStatus:
        if video and self._notes.read_document(video, NoteKind.NOTES) is not None:
            return ItemStatus.DONE
        # Marked by the user or agent, so saved sections do not bring it back.
        if stored is ItemStatus.FAILED:
            return ItemStatus.FAILED
        if video and self._notes.read_parts(video):
            return ItemStatus.IN_PROGRESS
        return ItemStatus.PENDING


def _job_id(source: str) -> str:
    digest = hashlib.sha1(source.encode(), usedforsecurity=False).hexdigest()
    return f"job-{digest[:12]}"


def _next_item(items: tuple[JobItem, ...]) -> JobItem | None:
    """Return the started video first, so work is finished before more begins."""
    for status in (ItemStatus.IN_PROGRESS, ItemStatus.PENDING):
        for item in items:
            if item.status is status:
                return item
    return None


def _next_action(item: JobItem | None, failed: int) -> str:
    if item is None:
        if failed:
            return f"No videos are left to try; {failed} failed."
        return "All videos are done; nothing is left to do."
    url = watch_url(item.video_id)
    if item.status is ItemStatus.IN_PROGRESS:
        return (
            f"Resume {item.video_id}: call get_video with {url}, save only the "
            "missing parts, then call finalize_note."
        )
    return (
        f"Start {item.video_id}: call get_video with {url}, save a section for "
        "each part, then call finalize_note."
    )
