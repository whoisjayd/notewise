import pytest

from notewise.domain.errors import AppError, ErrorCode
from notewise.domain.markdown_sections import Edit
from notewise.domain.models import NoteKind
from notewise.services import edit_service
from notewise.services.edit_service import SECTIONS_PER_PAGE, EditService
from notewise.services.note_service import DRAFT_MARKER


VIDEO_ID = "abcdefghijk"
CHAPTER = (
    "# Title\n\n## Overview\n\n### After this\n\n- x\n\n### Before\n\n- y\n\n"
    "## Idea\n\ntext about it\n\n### Check yourself\n\n1. Why?\n\n**Answers**\n\n"
    "1. So.\n\n## Summary\n\nsum\n\n## Terms\n\n| a | b |\n|-|-|\n| 1 | 2 |\n"
)


@pytest.fixture
def service(cached, notes):
    notes.documents[(VIDEO_ID, NoteKind.NOTES)] = CHAPTER + DRAFT_MARKER + "\n"
    return EditService(cached, notes)


def test_read_lists_headings_and_one_section(service):
    view = service.read_note(VIDEO_ID, section=3)

    assert [item.title for item in view.sections][:3] == [
        "Title",
        "Overview",
        "After this",
    ]
    assert view.total_sections == 8
    assert view.text.startswith("### Before")
    assert view.next_cursor is None


def test_read_pages(service, monkeypatch):
    monkeypatch.setattr(edit_service, "SECTIONS_PER_PAGE", 4)

    first = service.read_note(VIDEO_ID)
    second = service.read_note(VIDEO_ID, cursor=first.next_cursor)

    assert len(first.sections) == 4
    assert second.sections[0].section == 4
    assert SECTIONS_PER_PAGE == 100


def test_read_rejects_a_cursor_past_the_end(service):
    with pytest.raises(AppError) as error:
        service.read_note(VIDEO_ID, cursor=99)

    assert error.value.code is ErrorCode.INVALID_INPUT


def test_edit_changes_text_and_ends_the_draft_state(service, notes):
    result = service.edit_note(
        VIDEO_ID, [Edit("replace_text", old="text about it", new="better text")]
    )

    saved = notes.documents[(VIDEO_ID, NoteKind.NOTES)]
    assert "better text" in saved
    assert DRAFT_MARKER not in saved
    assert (result.edits, result.total_sections) == (1, 8)


def test_edit_refuses_a_result_that_breaks_the_template(service, notes):
    before = notes.documents[(VIDEO_ID, NoteKind.NOTES)]

    with pytest.raises(AppError) as error:
        service.edit_note(VIDEO_ID, [Edit("delete", 7)])

    assert "template" in error.value.message
    assert notes.documents[(VIDEO_ID, NoteKind.NOTES)] == before


def test_edit_a_quiz_skips_the_template(service, notes):
    notes.documents[(VIDEO_ID, NoteKind.QUIZ)] = "**Q1.** one\n\n**Q2.** two\n"

    service.edit_note(
        VIDEO_ID, [Edit("replace_text", old="two", new="2")], NoteKind.QUIZ
    )

    assert notes.documents[(VIDEO_ID, NoteKind.QUIZ)] == "**Q1.** one\n\n**Q2.** 2\n"


def test_a_missing_document_says_what_to_call(cached, notes):
    with pytest.raises(AppError) as error:
        EditService(cached, notes).read_note(VIDEO_ID)

    assert error.value.code is ErrorCode.NOT_FOUND
    assert "finalize_note" in error.value.hint
