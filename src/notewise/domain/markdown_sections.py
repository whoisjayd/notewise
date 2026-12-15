"""Read and edit a Markdown document by heading, leaving fenced code alone."""

import itertools
import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from notewise.domain.errors import AppError, ErrorCode


FENCE = re.compile(r" {0,3}(`{3,}|~{3,})(.*)")
HEADING = re.compile(r" {0,3}(#{1,6})(?=\s|$)")
_TITLE = re.compile(r" {0,3}#{1,6}\s*(.*?)\s*#*\s*$")

Operation = Literal["replace", "insert_after", "delete", "replace_text"]


@dataclass(frozen=True, slots=True)
class Section:
    """A heading and everything under it, down to the next heading of its level."""

    index: int
    level: int
    title: str
    start: int
    end: int


@dataclass(frozen=True)  # no slots: the MCP SDK needs the defaults
class Edit:
    """One change to a document.

    ``replace`` swaps a section, heading included, for ``markdown``;
    ``insert_after`` adds ``markdown`` after a section; ``delete`` removes one;
    ``replace_text`` changes the one place ``old`` occurs into ``new``.
    """

    op: Operation
    section: int | None = None
    markdown: str | None = None
    old: str | None = None
    new: str | None = None


def fenced_lines(lines: Sequence[str]) -> list[bool]:
    """Flag each line that is a code fence or inside one."""
    flags: list[bool] = []
    fence = ""
    for line in lines:
        marker = FENCE.match(line)
        flags.append(bool(fence or marker))
        if fence:
            if marker and marker[1].startswith(fence) and not marker[2].strip():
                fence = ""
        elif marker:
            fence = marker[1]
    return flags


def find_headings(lines: Sequence[str]) -> list[tuple[int, int]]:
    """Return (line number, level) for each heading outside fenced code."""
    found: list[tuple[int, int]] = []
    for number, (line, inside) in enumerate(
        zip(lines, fenced_lines(lines), strict=True)
    ):
        if not inside and (heading := HEADING.match(line)):
            found.append((number, len(heading[1])))
    return found


def sections(markdown: str) -> list[Section]:
    """List every section in document order. Index 0 is usually the title."""
    lines = markdown.splitlines()
    marks = find_headings(lines)
    found: list[Section] = []
    for index, (start, level) in enumerate(marks):
        end = next(
            (line for line, deeper in marks[index + 1 :] if deeper <= level),
            len(lines),
        )
        match = _TITLE.match(lines[start])
        found.append(Section(index, level, match[1] if match else "", start, end))
    return found


def read_section(markdown: str, index: int) -> str:
    """Return one section's text."""
    found = _find(sections(markdown), index)
    return "\n".join(markdown.splitlines()[found.start : found.end]).strip("\n")


def apply_edits(markdown: str, edits: Sequence[Edit]) -> str:
    """Return ``markdown`` with every edit applied, or raise ``AppError``.

    Section numbers refer to the document as it is now, whatever the order of
    the edits, so one call can change several sections. Text replacements then
    run on the result.
    """
    if not edits:
        raise _invalid("No edits were given.", "Pass at least one edit.")
    found = sections(markdown)
    lines = markdown.splitlines()
    structural = [edit for edit in edits if edit.op != "replace_text"]
    spans = [(_span(edit, found), edit) for edit in structural]
    _require_disjoint(spans)
    # From the bottom up, so earlier line numbers stay valid.
    for (start, end), edit in sorted(spans, key=lambda item: -item[0][0]):
        block = _block(edit)
        if edit.op == "insert_after":
            lines[end:end] = ([""] if end and lines[end - 1].strip() else []) + block
        else:
            lines[start:end] = block
    text = "\n".join(lines)
    for edit in edits:
        if edit.op == "replace_text":
            text = _replace_text(text, edit)
    return text.strip("\n") + "\n"


def _span(edit: Edit, found: Sequence[Section]) -> tuple[int, int]:
    if edit.section is None:
        raise _invalid(
            f"The {edit.op} edit has no section.", "Pass the section number."
        )
    target = _find(found, edit.section)
    if edit.op in {"replace", "delete"} and edit.section == 0:
        raise _invalid(
            "Section 0 is the whole document.",
            "Edit its sections, or use save_note with overwrite to replace it.",
        )
    if edit.op == "insert_after":
        return target.end, target.end
    return target.start, target.end


def _find(found: Sequence[Section], index: int) -> Section:
    if not 0 <= index < len(found):
        raise _invalid(
            f"There is no section {index}.",
            f"Pass a section from 0 to {len(found) - 1}, as read_note lists them.",
        )
    return found[index]


def _require_disjoint(spans: Sequence[tuple[tuple[int, int], Edit]]) -> None:
    """Refuse edits that touch the same lines, which have no clear order."""
    changed = sorted(
        (start, end) for (start, end), edit in spans if edit.op != "insert_after"
    )
    for (_, first_end), (second_start, _) in itertools.pairwise(changed):
        if second_start < first_end:
            raise _invalid(
                "Two edits overlap.",
                "A section and one of its subsections cannot both be edited in one call.",
            )
    for (point, _), edit in spans:
        if edit.op == "insert_after" and any(
            start < point < end for start, end in changed
        ):
            raise _invalid(
                "An insert falls inside a section that is also being changed.",
                "Insert after the section instead, or edit them in separate calls.",
            )


def _block(edit: Edit) -> list[str]:
    if edit.op == "delete":
        return []
    if edit.markdown is None or not edit.markdown.strip():
        raise _invalid(f"The {edit.op} edit has no markdown.", "Pass the new text.")
    return [*edit.markdown.strip("\n").splitlines(), ""]


def _replace_text(text: str, edit: Edit) -> str:
    if not edit.old or edit.new is None:
        raise _invalid(
            "A replace_text edit needs old and new.", "Pass the exact text to change."
        )
    count = text.count(edit.old)
    if count != 1:
        raise _invalid(
            f"The text to replace was found {count} times, not once.",
            "Include more surrounding text so that it matches one place."
            if count
            else "Copy it exactly from read_note.",
        )
    return text.replace(edit.old, edit.new, 1)


def _invalid(message: str, hint: str) -> AppError:
    return AppError(ErrorCode.INVALID_INPUT, message, hint=hint)
