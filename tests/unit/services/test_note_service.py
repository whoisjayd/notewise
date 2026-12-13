import pytest

from notewise.domain.errors import AppError, ErrorCode
from notewise.domain.models import NoteKind
from notewise.services.note_service import MAX_MARKDOWN_BYTES, NoteService


VIDEO_ID = "abcdefghijk"
URL = f"https://www.youtube.com/watch?v={VIDEO_ID}"


@pytest.fixture
def service(cached, notes):
    return NoteService(cached, notes)


def test_save_part_reports_what_is_missing(service):
    saved = service.save_note(VIDEO_ID, "text", part=2)

    assert (saved.part, saved.missing_parts) == (2, (1,))


def test_save_whole_document(service, notes):
    saved = service.save_note(VIDEO_ID, "quiz", kind=NoteKind.QUIZ)

    assert (saved.part, saved.missing_parts) == (None, ())
    assert notes.documents[(VIDEO_ID, NoteKind.QUIZ)] == "quiz"


@pytest.mark.parametrize(
    "arguments",
    [
        {"markdown": "  \n"},
        {"markdown": "x" * (MAX_MARKDOWN_BYTES + 1)},
        {"markdown": "x", "part": 3},
        {"markdown": "x", "part": 1, "kind": NoteKind.QUIZ},
    ],
)
def test_save_rejects_bad_input(service, arguments):
    with pytest.raises(AppError) as error:
        service.save_note(VIDEO_ID, **arguments)

    assert error.value.code is ErrorCode.INVALID_INPUT


def test_save_for_unknown_video(service):
    with pytest.raises(AppError) as error:
        service.save_note("zzzzzzzzzzz", "x")

    assert "get_video" in error.value.hint


def test_save_part_without_transcript(service, cached):
    cached.transcripts.clear()

    with pytest.raises(AppError) as error:
        service.save_note(VIDEO_ID, "x", part=1)

    assert error.value.code is ErrorCode.NOT_FOUND


def test_finalize_assembles_in_order_and_twice_is_safe(service, notes):
    service.save_note(VIDEO_ID, "second", part=2)
    service.save_note(VIDEO_ID, "first\n", part=1)

    first = service.finalize_note(VIDEO_ID)
    again = service.finalize_note(VIDEO_ID)

    assert first == again
    assert notes.documents[(VIDEO_ID, NoteKind.NOTES)] == (
        "# Lecture\n\n"
        f"## Start ([0:00]({URL}&t=0s))\n\nfirst\n\n"
        f"## End ([1:15]({URL}&t=75s))\n\nsecond\n"
    )


def test_finalize_demotes_headings_outside_code(service, notes):
    section = "# Top\n## Sub\n````md\n```\n# code\n````\n~~~\n# more\n~~~"
    service.save_note(VIDEO_ID, section, part=1)

    service.finalize_note(VIDEO_ID, allow_gaps=True)

    document = notes.documents[(VIDEO_ID, NoteKind.NOTES)]
    assert "### Top\n#### Sub\n````md\n```\n# code\n````\n~~~\n# more\n~~~" in document


def test_finalize_refuses_gaps(service):
    service.save_note(VIDEO_ID, "text", part=1)

    with pytest.raises(AppError, match="Parts without a section: 2"):
        service.finalize_note(VIDEO_ID)

    assert service.finalize_note(VIDEO_ID, allow_gaps=True).missing_parts == (2,)


def test_finalize_needs_a_section_and_keeps_a_whole_document(service, notes):
    service.save_note(VIDEO_ID, "handwritten")

    with pytest.raises(AppError, match="No sections"):
        service.finalize_note(VIDEO_ID, allow_gaps=True)

    assert notes.documents[(VIDEO_ID, NoteKind.NOTES)] == "handwritten"
