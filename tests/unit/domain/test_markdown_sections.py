import pytest

from notewise.domain.errors import AppError, ErrorCode
from notewise.domain.markdown_sections import Edit, apply_edits, read_section, sections


DOC = """# Title

## One

text one

### Sub

```
# not a heading
```

## Two

text two
"""


def test_sections_ignore_headings_inside_code():
    found = sections(DOC)

    assert [(s.index, s.level, s.title) for s in found] == [
        (0, 1, "Title"),
        (1, 2, "One"),
        (2, 3, "Sub"),
        (3, 2, "Two"),
    ]


def test_a_section_includes_its_subsections():
    text = read_section(DOC, 1)

    assert text.startswith("## One")
    assert "### Sub" in text
    assert "text two" not in text


def test_replace_insert_and_delete_use_the_original_numbers():
    edited = apply_edits(
        DOC,
        [
            Edit("replace", 3, markdown="## Two\n\nnew two"),
            Edit("delete", 2),
            Edit("insert_after", 1, markdown="## Between\n\nmid"),
        ],
    )

    assert "new two" in edited
    assert "text two" not in edited
    assert "### Sub" not in edited
    assert edited.index("## One") < edited.index("## Between") < edited.index("## Two")


def test_replace_text_needs_exactly_one_match():
    assert "text 1" in apply_edits(
        DOC, [Edit("replace_text", old="text one", new="text 1")]
    )

    for old in ("text", "absent"):
        with pytest.raises(AppError) as error:
            apply_edits(DOC, [Edit("replace_text", old=old, new="x")])
        assert error.value.code is ErrorCode.INVALID_INPUT


@pytest.mark.parametrize(
    "edits",
    [
        [],
        [Edit("replace", 0, markdown="# x")],
        [Edit("delete", 9)],
        [Edit("replace", markdown="## x")],
        [Edit("replace", 1)],
        [Edit("replace", 1, markdown="## a"), Edit("delete", 2)],
        [Edit("replace_text", old="", new="x")],
    ],
)
def test_bad_edits_are_refused(edits):
    with pytest.raises(AppError) as error:
        apply_edits(DOC, edits)

    assert error.value.code is ErrorCode.INVALID_INPUT
    assert error.value.hint


def test_an_insert_inside_a_replaced_section_is_refused():
    doc = "# T\n\n## One\n\n### A\n\na\n\n### B\n\nb\n"

    with pytest.raises(AppError):
        apply_edits(
            doc,
            [
                Edit("replace", 1, markdown="## x"),
                Edit("insert_after", 2, markdown="y"),
            ],
        )
