import re

from hypothesis import given
from hypothesis import strategies as st

from notewise.domain.models import Chapter, Segment
from notewise.domain.transcript_chunking import build_parts, format_timestamp


times = st.integers(min_value=0, max_value=20_000).map(float)
segments = st.lists(
    st.builds(Segment, start=times, duration=times, text=st.text(max_size=300)),
    max_size=30,
).map(lambda items: sorted(items, key=lambda item: item.start))
chapters = st.lists(
    st.builds(Chapter, title=st.sampled_from(["A", "A (2)", "B"]), start=times),
    max_size=6,
)


def body(part):
    lines = part.text.split("\n")
    return "".join(re.sub(r"^\[[\d:]+\] ", "", line) for line in lines)


@given(segments, chapters, st.integers(min_value=40, max_value=400))
def test_parts_keep_all_text_in_order_within_the_limit(items, marks, limit):
    parts = build_parts(items, marks, max_bytes=limit)

    assert [part.index for part in parts] == list(range(1, len(parts) + 1))
    assert all(len(part.text.encode()) <= limit for part in parts)
    kept = "".join("".join(body(part).split()) for part in parts)
    assert kept == "".join("".join(item.text.split()) for item in items)


def test_speech_before_the_first_chapter_is_kept():
    parts = build_parts(
        [Segment(1, 1, "early"), Segment(20, 1, "later")], [Chapter("Topic", 10)]
    )

    assert [part.title for part in parts] == ["Introduction", "Topic"]


def test_repeated_chapter_titles_stay_separate():
    marks = [Chapter("A (2)", 0), Chapter("A", 10), Chapter("A", 20)]
    parts = build_parts([Segment(n, 1, "x") for n in (0, 10, 20)], marks)

    assert [part.title for part in parts] == ["A (2)", "A", "A"]


def test_words_are_not_cut():
    parts = build_parts([Segment(0, 1, "alpha bravo charlie")], max_bytes=18)

    assert " ".join(body(part) for part in parts).split() == [
        "alpha",
        "bravo",
        "charlie",
    ]


def test_hours_appear_only_when_needed():
    assert (format_timestamp(65), format_timestamp(3665)) == ("1:05", "1:01:05")
