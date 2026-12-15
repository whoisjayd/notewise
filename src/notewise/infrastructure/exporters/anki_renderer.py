"""Turn a quiz into a text file that Anki imports as Basic cards."""

import re

from notewise.domain.quiz import QuizQuestion, parse_quiz
from notewise.infrastructure.exporters.html_renderer import render_body


_WHITESPACE = re.compile(r"\s+")
_PARAGRAPH = re.compile(r"<p>(.*)</p>", re.DOTALL)
_BREAKS = re.compile(r">\s*\n\s*<|\n")


def render_anki(markdown: str, title: str) -> bytes:
    """Return tab-separated cards: the question and options, the answer, a topic tag."""
    header = [
        "#separator:tab",
        "#html:true",
        "#notetype:Basic",
        f"#deck:{_field(title) or 'NoteWise'}",
        "#tags column:3",
    ]
    cards = [_card(question) for question in parse_quiz(markdown)]
    return ("\n".join([*header, *cards]) + "\n").encode()


def _card(question: QuizQuestion) -> str:
    options = "".join(
        f"<br>{letter}) {_inline(text)}" for letter, text in question.options
    )
    front = f"{_inline(question.question)}{options}"
    correct = dict(question.options)[question.answer]
    back = f"<b>{question.answer}) {_inline(correct)}</b>"
    if question.explanation:
        back += f"<br><br>{_inline(question.explanation)}"
    tag = _WHITESPACE.sub("_", question.topic.strip()) if question.topic else ""
    return "\t".join((_field(front), _field(back), _field(tag)))


def _html(markdown: str) -> str:
    """Sanitized HTML for a card field, on one line."""
    page = render_body(markdown, rich=False).replace(' dir="auto"', "")
    return _BREAKS.sub(lambda match: "" if match[0] != "\n" else " ", page).strip()


def _inline(markdown: str) -> str:
    """The same, without the paragraph that wraps a single paragraph."""
    page = _html(markdown)
    single = _PARAGRAPH.fullmatch(page)
    return single[1] if single and "<p>" not in single[1] else page


def _field(text: str) -> str:
    """A field cannot hold a tab or a line break."""
    return _WHITESPACE.sub(" ", text.replace("\t", " ")).strip()
