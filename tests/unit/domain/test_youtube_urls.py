import contextlib

import pytest
from hypothesis import given
from hypothesis import strategies as st

from notewise.domain.errors import AppError
from notewise.domain.youtube_urls import parse_reference


VIDEO = "abcdefghijk"


@pytest.mark.parametrize(
    "value",
    [
        VIDEO,
        f"youtube.com/watch?v={VIDEO}",
        f"www.youtube.com/shorts/{VIDEO}",
        f"youtube-nocookie.com/embed/{VIDEO}",
        f"https://youtu.be/{VIDEO}?t=3",
        f"https://music.youtube.com/watch?v={VIDEO}",
    ],
)
def test_accepted_forms(value):
    assert parse_reference(value).video_id == VIDEO


@pytest.mark.parametrize(
    "value",
    [
        "https://[abc",
        "http://[::1",
        "https://youtube.com℀/x",
        f"https://youtube.com.evil.test/watch?v={VIDEO}",
        f"file://youtube.com/watch?v={VIDEO}",
    ],
)
def test_rejected_forms_raise_app_errors(value):
    with pytest.raises(AppError):
        parse_reference(value)


@given(st.text(), st.sampled_from(["", "https://", "https://youtube.com/", "//["]))
def test_any_input_only_raises_app_errors(text, prefix):
    with contextlib.suppress(AppError):
        parse_reference(prefix + text)
