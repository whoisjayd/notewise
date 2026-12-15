import pytest

from notewise.domain.errors import AppError, ErrorCode
from notewise.domain.models import (
    CaptionSource,
    Chapter,
    NoteKind,
    Segment,
    Transcript,
    VideoInfo,
)
from notewise.services.note_service import (
    MAX_MARKDOWN_BYTES,
    MAX_SECTIONS_PER_SAVE,
    NoteService,
    Section,
)


VIDEO_ID = "abcdefghijk"
URL = f"https://www.youtube.com/watch?v={VIDEO_ID}"

CHAPTER = (
    "# Edited\n\n## Overview\n\n### Goals\n\n- x\n\n### Before\n\n- y\n\n## Idea\n\n"
    "### Check\n\n1. Why?\n\n**Answers**\n\n1. So.\n\n## Summary\n\ntext\n\n"
    "## Terms\n\n| a | b |\n|-|-|\n| 1 | 2 |\n"
)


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
        f"## End ([1:15]({URL}&t=75s))\n\nsecond\n\n<!-- notewise:draft -->\n"
    )


def test_finalize_demotes_headings_outside_code(service, notes):
    section = "# Top\n## Sub\n````md\n```\n# code\n````\n~~~\n# more\n~~~"
    service.save_note(VIDEO_ID, section, part=1)

    service.finalize_note(VIDEO_ID, allow_gaps=True)

    document = notes.documents[(VIDEO_ID, NoteKind.NOTES)]
    assert "## Top\n### Sub\n````md\n```\n# code\n````\n~~~\n# more\n~~~" in document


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


def test_a_chapter_title_cannot_break_its_heading(repository, notes):
    video = VideoInfo(
        "abcdefghijk", "T", chapters=(Chapter("A\n# B", 0), Chapter("C", 60))
    )
    repository.save_video(video)
    segments = (Segment(0, 1, "a"), Segment(70, 1, "c"))
    repository.save_transcript(
        Transcript(video.video_id, "en", CaptionSource.MANUAL, segments)
    )
    service = NoteService(repository, notes)
    for part in (1, 2):
        service.save_note(video.video_id, "body", part=part)

    service.finalize_note(video.video_id)

    assert "## A # B\n" in notes.documents[(video.video_id, NoteKind.NOTES)]


def test_a_section_with_its_own_heading_gets_no_part_heading(service, notes):
    service.save_note(VIDEO_ID, "### Trees\n\nbody", part=1)
    service.save_note(VIDEO_ID, "<!-- covered under Trees -->", part=2)

    service.finalize_note(VIDEO_ID)

    assert notes.documents[(VIDEO_ID, NoteKind.NOTES)] == (
        "# Lecture\n\n### Trees\n\nbody\n\n<!-- notewise:draft -->\n"
    )


def test_finalize_renumbers_and_merges_footnotes(service, notes):
    first = "## A\n\none[^1] two[^x]\n\n[^1]: Book.\n[^x]: Site,\n    page 2."
    second = "## B\n\nthree[^1]\n```\nkeep[^1]\n```\n\n[^1]: Book."
    service.save_note(VIDEO_ID, first, part=1)
    service.save_note(VIDEO_ID, second, part=2)

    service.finalize_note(VIDEO_ID)
    document = notes.documents[(VIDEO_ID, NoteKind.NOTES)]

    assert "one[^1] two[^2]" in document
    assert "three[^1]" in document
    assert "keep[^1]\n```" in document
    assert "[^1]: Book.\n[^2]: Site, page 2.\n" in document
    assert document.count("Book.") == 1


def test_finalize_keeps_an_edited_document(service, notes):
    for part in (1, 2):
        service.save_note(VIDEO_ID, f"text {part}", part=part)
    service.finalize_note(VIDEO_ID)
    service.save_note(VIDEO_ID, CHAPTER, overwrite=True)

    with pytest.raises(AppError) as error:
        service.finalize_note(VIDEO_ID)

    assert error.value.code is ErrorCode.OUTPUT_EXISTS
    assert notes.documents[(VIDEO_ID, NoteKind.NOTES)] == CHAPTER
    service.finalize_note(VIDEO_ID, overwrite=True)
    assert "text 2" in notes.documents[(VIDEO_ID, NoteKind.NOTES)]


def test_a_whole_document_cannot_skip_drafted_parts(service):
    service.save_note(VIDEO_ID, "one", part=1)

    with pytest.raises(AppError) as error:
        service.save_note(VIDEO_ID, "# Everything")

    assert "2" in error.value.message
    service.finalize_note(VIDEO_ID, allow_gaps=True)
    service.save_note(VIDEO_ID, CHAPTER, overwrite=True)


def test_an_edited_chapter_must_follow_the_template(service, notes):
    for part in (1, 2):
        service.save_note(VIDEO_ID, f"text {part}", part=part)
    service.finalize_note(VIDEO_ID)

    with pytest.raises(AppError) as error:
        service.save_note(VIDEO_ID, "# Edited", overwrite=True)
    assert "template" in error.value.message

    notes.documents[(VIDEO_ID, NoteKind.NOTES)] = "# Edited in place"
    with pytest.raises(AppError) as error:
        service.finalize_note(VIDEO_ID)
    assert error.value.code is ErrorCode.INVALID_INPUT


def test_save_sections_stores_each_part(service, notes):
    saved = service.save_sections(VIDEO_ID, [Section(2, "second"), Section(1, "first")])

    assert saved.saved_parts == (2, 1)
    assert saved.part == 1
    assert saved.missing_parts == ()
    assert notes.parts[VIDEO_ID] == {1: "first", 2: "second"}


@pytest.mark.parametrize(
    "sections",
    [
        [],
        [Section(1, "a"), Section(1, "b")],
        [Section(1, "a"), Section(9, "b")],
        [Section(1, "a"), Section(2, "  ")],
    ],
)
def test_save_sections_writes_nothing_when_one_is_bad(service, notes, sections):
    with pytest.raises(AppError) as error:
        service.save_sections(VIDEO_ID, sections)

    assert error.value.code is ErrorCode.INVALID_INPUT
    assert not notes.parts.get(VIDEO_ID)


def test_save_sections_limits_one_call(service):
    many = [Section(1, "x")] * (MAX_SECTIONS_PER_SAVE + 1)

    with pytest.raises(AppError):
        service.save_sections(VIDEO_ID, many)
