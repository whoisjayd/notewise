import pytest

from notewise.domain.errors import AppError, ErrorCode
from notewise.domain.quiz import parse_quiz


QUIZ = """# Quiz: Trees

## Search

**Q1.** What does a *BST* give you?

A) Order
B) Nothing
C) Colour
D) Speed

**Answer: A)**
**Explanation:** Keys stay sorted.
Both children obey it.

## Balance

**Q2.** Pick one.

```text
A) not an option
```

A) one
B) two

**Answer: B)**

**Q3.** Broken: the answer letter is not an option.

A) one
B) two

**Answer: Z)**

## Answer Key

Q1 - A
"""


def test_questions_are_read_with_topic_options_and_explanation():
    first, second = parse_quiz(QUIZ)

    assert first.topic == "Search"
    assert first.question == "What does a *BST* give you?"
    assert first.options[0] == ("A", "Order")
    assert (first.answer, len(first.options)) == ("A", 4)
    assert first.explanation == "Keys stay sorted.\nBoth children obey it."
    assert second.topic == "Balance"
    assert "A) not an option" in second.question
    assert (second.answer, second.explanation) == ("B", "")


def test_an_incomplete_question_is_skipped():
    assert [q.answer for q in parse_quiz(QUIZ)] == ["A", "B"]


@pytest.mark.parametrize("text", ["# Notes\n\n## Idea\n\nProse only.", ""])
def test_a_document_without_questions_is_refused(text):
    with pytest.raises(AppError) as error:
        parse_quiz(text)

    assert error.value.code is ErrorCode.INVALID_INPUT
    assert "quiz" in error.value.hint
