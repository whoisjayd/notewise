import pytest

from notewise.domain.note_structure import structure_problems


SELF_TEST = "### Check yourself\n\n1. Why?\n\n**Answers**\n\n1. Because.\n"
CHAPTER = (
    "# Title\n\n## Overview\n\n### After this chapter\n\n- x\n\n### Before you start\n\n"
    f"- y\n\n## An idea\n\ntext\n\n```md\n## not a heading\n```\n\n{SELF_TEST}\n"
    "## Summary\n\ntext\n\n## Key terms\n\n| a | b |\n|-|-|\n| 1 | 2 |\n"
)


def test_a_chapter_that_follows_the_template_passes():
    assert structure_problems(CHAPTER) == []


def test_headings_may_be_in_any_language():
    translated = CHAPTER.replace("Overview", "Überblick").replace(
        "Answers", "Antworten"
    )

    assert structure_problems(translated) == []


@pytest.mark.parametrize(
    ("old", "new", "problem"),
    [
        ("# Title", "Title", "# Title"),
        ("## Summary\n\ntext\n", "", "four or more"),
        ("### Before you start", "Before", "subsections"),
        ("**Answers**", "Answers", "self-test"),
        ("## Summary\n\ntext\n", "## Summary\n\n### Stray\n\ntext\n", "no subsections"),
        ("1. Because.", "Because.", "self-test"),
        ("| a | b |\n|-|-|\n| 1 | 2 |", "none", "key terms"),
    ],
)
def test_each_missing_piece_is_named(old, new, problem):
    assert problem in " ".join(structure_problems(CHAPTER.replace(old, new)))


def test_an_idea_section_without_subsections_has_no_self_test():
    assert structure_problems(CHAPTER.replace(SELF_TEST, "")) != []
