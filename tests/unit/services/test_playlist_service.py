import pytest

from notewise.domain.errors import AppError, ErrorCode
from notewise.domain.models import (
    ItemStatus,
    NoteKind,
    Playlist,
    PlaylistEntry,
    VideoInfo,
)
from notewise.services.playlist_service import PlaylistService


FIRST = "abcdefghijk"
SECOND = "lmnopqrstuv"
PLAYLIST = "https://www.youtube.com/playlist?list=PL0123456789AB"


@pytest.fixture
def service(provider, repository, notes):
    return PlaylistService(provider, repository, notes)


def statuses(overview):
    return [item.status for item in overview.items]


def test_open_job_reuses_and_extends(service, provider):
    first = service.open_job("PL0123456789AB")
    provider.playlist = Playlist(
        "PL0123456789AB",
        "Course",
        (PlaylistEntry("wwwwwwwwwww", "New"), PlaylistEntry(FIRST, "One")),
    )

    second = service.open_job(
        f"https://youtube.com/watch?v={FIRST}&list=PL0123456789AB"
    )

    assert second.job_id == first.job_id
    assert first.source == PLAYLIST
    assert [item.video_id for item in second.items] == [FIRST, SECOND, "wwwwwwwwwww"]
    assert (second.total, second.pending, second.next_video_id) == (3, 3, FIRST)
    assert "Start" in second.next_action


def test_open_batch_of_urls(service, repository):
    repository.save_video(VideoInfo(FIRST, "Known"))

    job = service.open_job(f"https://youtu.be/{FIRST}\n\n{SECOND}\n{FIRST}\n")

    assert job.title == "2 videos"
    assert [item.title for item in job.items] == ["Known", SECOND]
    assert service.open_job(f"{FIRST}\n{SECOND}").job_id == job.job_id


def test_status_follows_the_saved_files(service, repository, notes):
    job_id = service.open_job(f"{FIRST}\n{SECOND}").job_id
    repository.save_video(VideoInfo(FIRST, "One"))
    repository.save_video(VideoInfo(SECOND, "Two"))
    notes.parts[SECOND] = {1: "text"}

    started = service.get_job(job_id)
    notes.documents[(FIRST, NoteKind.NOTES)] = "done"
    notes.documents[(SECOND, NoteKind.NOTES)] = "done"
    finished = service.get_job(job_id)
    notes.documents.clear()
    deleted = service.get_job(job_id)

    assert (started.next_video_id, started.in_progress) == (SECOND, 1)
    assert "Resume" in started.next_action
    assert (finished.done, finished.next_video_id) == (2, None)
    assert "All videos are done" in finished.next_action
    assert statuses(deleted) == [ItemStatus.PENDING, ItemStatus.IN_PROGRESS]
    assert repository.load_job(job_id).items[0].status is ItemStatus.PENDING


def test_failed_videos_are_not_offered(service, repository):
    job_id = service.open_job(FIRST).job_id
    repository.set_item_status(job_id, FIRST, ItemStatus.FAILED, "no captions")

    job = service.get_job(job_id)

    assert (job.failed, job.next_video_id) == (1, None)
    assert job.items[0].error == "no captions"
    assert "1 failed" in job.next_action


@pytest.mark.parametrize("source", ["", f"{FIRST}\nPL0123456789AB", "nonsense"])
def test_open_job_rejects_bad_source(service, source):
    with pytest.raises(AppError) as error:
        service.open_job(source)

    assert error.value.code is ErrorCode.INVALID_INPUT


def test_empty_playlist(service, provider):
    provider.playlist = Playlist("PL0123456789AB", "Empty", ())

    with pytest.raises(AppError) as error:
        service.open_job(PLAYLIST)

    assert error.value.code is ErrorCode.UNAVAILABLE


def test_unknown_job(service):
    with pytest.raises(AppError) as error:
        service.get_job("job-missing")

    assert "open_job" in error.value.hint


def test_mark_failed_moves_the_job_on(service):
    job_id = service.open_job(f"{FIRST}\n{SECOND}").job_id

    job = service.mark_failed(job_id, FIRST, "no_captions:\n none")

    assert statuses(job) == [ItemStatus.FAILED, ItemStatus.PENDING]
    assert job.items[0].error == "no_captions: none"
    assert (job.failed, job.next_video_id) == (1, SECOND)
    assert statuses(service.get_job(job_id))[0] is ItemStatus.FAILED


@pytest.mark.parametrize(("job", "video"), [("job-none", FIRST), (None, "x" * 11)])
def test_mark_failed_rejects_unknown(service, job, video):
    job_id = service.open_job(FIRST).job_id

    with pytest.raises(AppError) as caught:
        service.mark_failed(job or job_id, video, "why")

    assert caught.value.code is ErrorCode.NOT_FOUND


def test_get_job_pages_items_and_counts_all(service, provider):
    entries = tuple(PlaylistEntry(f"video{n:06d}", str(n)) for n in range(120))
    provider.playlist = Playlist("PL0123456789AB", "Long", entries)

    first = service.open_job(PLAYLIST)
    last = service.get_job(first.job_id, 100)

    assert (len(first.items), first.next_cursor, first.total) == (50, 50, 120)
    assert (len(last.items), last.next_cursor, last.pending) == (20, None, 120)


@pytest.mark.parametrize("cursor", [-1, 1])
def test_get_job_rejects_a_bad_cursor(service, cursor):
    job_id = service.open_job(FIRST).job_id

    with pytest.raises(AppError) as caught:
        service.get_job(job_id, cursor)

    assert caught.value.code is ErrorCode.INVALID_INPUT


def test_a_started_video_marked_failed_stays_skipped(service, repository, notes):
    job_id = service.open_job(f"{FIRST}\n{SECOND}").job_id
    repository.save_video(VideoInfo(FIRST, "One"))
    notes.parts[FIRST] = {1: "section"}

    job = service.mark_failed(job_id, FIRST, "blocked")

    assert statuses(job)[0] is ItemStatus.FAILED
    assert job.next_video_id == SECOND


def test_get_job_leaves_the_stored_job_alone(service, repository, notes):
    job_id = service.open_job(FIRST).job_id
    repository.save_video(VideoInfo(FIRST, "One"))
    notes.documents[(FIRST, NoteKind.NOTES)] = "done"

    assert service.get_job(job_id).done == 1
    assert repository.load_job(job_id).items[0].status is ItemStatus.PENDING
