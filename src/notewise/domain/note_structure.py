"""Check that a finished chapter follows the fixed template.

The template is described in the skill. Only the shape is checked, never the
wording of a heading, so that notes can be written in any language.
"""

import re


_FENCE = re.compile(r" {0,3}(```|~~~)")
_HEADING = re.compile(r"(#{1,6}) +(.*)")
_NUMBERED = re.compile(r"\d+[.)] ")
_ANSWERS_LABEL = re.compile(r"\*\*[^*]+\*\*:?")
# Overview, at least one section of ideas, summary and key terms.
_MIN_SECTIONS = 4
_MIN_OVERVIEW_PARTS = 2

Section = tuple[str, list[str]]


def structure_problems(markdown: str) -> list[str]:
    """Return what is missing from a chapter, or an empty list."""
    lines = _outside_code(markdown)
    problems = []
    if not lines or not lines[0].startswith("# "):
        problems.append("start with the '# Title' line")
    sections = _split(lines, level=2)
    if len(sections) < _MIN_SECTIONS:
        problems.append(
            "use four or more '##' sections: overview, ideas, summary, key terms"
        )
        return problems
    overview, *ideas, summary, terms = sections
    if len(_split(overview[1], level=3)) < _MIN_OVERVIEW_PARTS:
        problems.append(
            f"'{overview[0]}' needs '###' subsections for what the reader will be "
            "able to do and what to know first"
        )
    problems.extend(
        f"'{title}' must end with a '###' self-test: numbered questions, a bold "
        "answers label, then numbered answers"
        for title, body in ideas
        if not _ends_with_self_test(body)
    )
    problems.extend(
        f"'{title}' is one of the two closing sections, summary and key terms, "
        "which have no subsections"
        for title, body in (summary, terms)
        if _split(body, level=3)
    )
    if not any(line.startswith("|") for line in terms[1]):
        problems.append(f"the last section, '{terms[0]}', must be a table of key terms")
    return problems


def _outside_code(markdown: str) -> list[str]:
    """Return the non-blank lines that are not inside a code block."""
    lines: list[str] = []
    fence = ""
    for line in markdown.splitlines():
        match = _FENCE.match(line)
        if match and fence in {"", match[1]}:
            fence = "" if fence else match[1]
        elif not fence and line.strip() and not line.startswith("<!--"):
            lines.append(line.rstrip())
    return lines


def _split(lines: list[str], *, level: int) -> list[Section]:
    """Group the lines under each heading of ``level``."""
    sections: list[Section] = []
    for line in lines:
        heading = _HEADING.fullmatch(line)
        if heading and len(heading[1]) == level:
            sections.append((heading[2], []))
        elif sections:
            sections[-1][1].append(line)
    return sections


def _ends_with_self_test(body: list[str]) -> bool:
    subsections = _split(body, level=3)
    if not subsections:
        return False
    test = subsections[-1][1]
    return any(
        _ANSWERS_LABEL.fullmatch(line)
        and any(map(_NUMBERED.match, test[:index]))
        and any(map(_NUMBERED.match, test[index + 1 :]))
        for index, line in enumerate(test)
    )
