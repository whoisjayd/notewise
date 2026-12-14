"""Each expectation runs against the fake and the real adapter."""

import pytest
from conftest import VIDEO_ID, make_transcript, make_video

from notewise.domain.errors import AppError, ErrorCode
from notewise.domain.models import ItemStatus, Job, JobItem, NoteKind, Part


PART = Part(1, "Start", 0, 60, "text")


def test_videos_round_trip(any_repository):
    assert any_repository.load_video(VIDEO_ID) is None

    any_repository.save_video(make_video())

    assert any_repository.load_video(VIDEO_ID) == make_video()


def test_the_last_saved_transcript_is_current(any_repository):
    english, french = make_transcript(), make_transcript(language="fr")

    any_repository.save_transcript(english)
    any_repository.save_transcript(french)
    assert any_repository.load_transcript(VIDEO_ID) == french

    any_repository.save_transcript(english)
    assert any_repository.load_transcript(VIDEO_ID) == english
    assert any_repository.load_transcript(VIDEO_ID, "fr") == french
    assert any_repository.load_transcript(VIDEO_ID, "de") is None


def test_jobs_keep_order_and_status(any_repository):
    job = Job("job-1", "src", "Title", (JobItem("b", "B"), JobItem("a", "A")))
    any_repository.save_job(job)

    any_repository.set_item_status("job-1", "a", ItemStatus.FAILED, "why")

    failed = JobItem("a", "A", ItemStatus.FAILED, "why")
    assert any_repository.load_job("job-1").items == (JobItem("b", "B"), failed)
    assert any_repository.find_job("src").job_id == "job-1"
    assert any_repository.find_job("other") is None
    assert any_repository.load_job("job-2") is None


def test_parts_and_documents_are_read_back(any_notes):
    video = make_video()
    assert any_notes.read_parts(video) == {}
    assert any_notes.read_document(video, NoteKind.NOTES) is None

    any_notes.save_part(video, PART, "section")
    any_notes.save_document(video, NoteKind.QUIZ, "quiz")

    assert any_notes.read_parts(video) == {1: "section"}
    assert any_notes.read_document(video, NoteKind.QUIZ) == "quiz"
    assert any_notes.read_document(video, NoteKind.NOTES) is None


def test_other_content_needs_overwrite(any_notes):
    video = make_video()
    any_notes.save_part(video, PART, "first")
    any_notes.save_part(video, PART, "first")

    with pytest.raises(AppError) as caught:
        any_notes.save_part(video, PART, "second")
    assert caught.value.code is ErrorCode.OUTPUT_EXISTS

    any_notes.save_part(video, PART, "second", overwrite=True)
    assert any_notes.read_parts(video) == {1: "second"}
