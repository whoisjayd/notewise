"""Canary against the real site: ``uv run pytest tests/live -m live``."""

import pytest

from notewise.domain.models import CaptionSource
from notewise.infrastructure.youtube_client import YouTubeClient


pytestmark = pytest.mark.live

VIDEO = "jNQXAC9IVRw"  # "Me at the zoo", the first upload; unlikely to disappear.


def test_video_metadata():
    video = YouTubeClient().fetch_video(VIDEO)
    assert video.title == "Me at the zoo"
    assert 15 <= video.duration <= 25
    assert "en" in video.languages


def test_original_transcript():
    transcript = YouTubeClient().fetch_transcript(VIDEO)
    assert transcript.language.startswith("en")
    assert transcript.source is CaptionSource.MANUAL
    assert "elephants" in " ".join(segment.text for segment in transcript.segments)
