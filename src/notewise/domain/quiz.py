"""Read the multiple-choice quiz a coding agent writes.

The format is fixed in the skill's ``quiz.md``: ``**Qn.**`` questions, four
``A)`` options, ``**Answer: X)**`` and ``**Explanation:**``.
"""

import re
from dataclasses import dataclass

from notewise.domain.errors import AppError, ErrorCode
from notewise.domain.markdown_sections import fenced_lines


_QUESTION = re.compile(r"\*\*Q\d+\.\*\*\s*(.*)")
_OPTION = re.compile(r"([A-Z])\)\s+(.*)")
_ANSWER = re.compile(r"\*\*Answer:\s*([A-Z])\)?\*\*")
_EXPLANATION = re.compile(r"\*\*Explanation:\*\*\s*(.*)")
_HEADING = re.compile(r"#{1,6}\s+(.*)")


@dataclass(frozen=True, slots=True)
class QuizQuestion:
    """One question with its options, the letter of the answer and why."""

    topic: str
    question: str
    options: tuple[tuple[str, str], ...]
    answer: str
    explanation: str


def parse_quiz(markdown: str) -> list[QuizQuestion]:
    """Return the questions of a quiz, or raise ``AppError`` when there are none."""
    lines = markdown.splitlines()
    fenced = fenced_lines(lines)
    questions: list[QuizQuestion] = []
    topic = ""
    block: list[str] = []

    def close() -> None:
        if block and (found := _question(topic, block)):
            questions.append(found)
        block.clear()

    for line, inside in zip(lines, fenced, strict=True):
        heading = None if inside else _HEADING.fullmatch(line)
        if not inside and _QUESTION.match(line):
            close()
            block.append(line)
        elif heading:
            close()
            topic = heading[1].strip()
        elif block:
            block.append(line)
    close()
    if not questions:
        raise AppError(
            ErrorCode.INVALID_INPUT,
            "No quiz questions were found in this document.",
            hint="Anki cards come from a quiz: export with kind quiz.",
        )
    return questions


def _question(topic: str, block: list[str]) -> QuizQuestion | None:
    """Return the question in ``block``, or ``None`` when it is not complete."""
    asked = _QUESTION.match(block[0])
    stem: list[str] = [asked[1]] if asked else []
    options: list[tuple[str, str]] = []
    answer = ""
    explanation: list[str] = []
    for line, inside in zip(block[1:], fenced_lines(block)[1:], strict=True):
        if explanation or (not inside and _EXPLANATION.match(line)):
            match = _EXPLANATION.match(line)
            explanation.append(match[1] if match and not explanation else line)
        elif inside:
            (explanation if answer else stem).append(line)
        elif found := _ANSWER.match(line):
            answer = found[1]
        elif option := _OPTION.match(line):
            options.append((option[1], option[2].strip()))
        elif not options and not answer:
            stem.append(line)
    letters = {letter for letter, _ in options}
    if not options or answer not in letters:
        return None
    return QuizQuestion(
        topic,
        "\n".join(stem).strip(),
        tuple(options),
        answer,
        "\n".join(explanation).strip(),
    )
