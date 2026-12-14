import io
import json
import logging
from types import SimpleNamespace

import pytest
from youtube_transcript_api import _errors as api_errors
from yt_dlp.utils import DownloadError

from notewise.domain.errors import AppError, ErrorCode
from notewise.domain.models import CaptionSource, Chapter, PlaylistEntry, Segment
from notewise.infrastructure import youtube_client
from notewise.infrastructure.youtube_client import YouTubeClient


VIDEO = "jNQXAC9IVRw"
PLAYLIST = "PL1234567890abc"


def track(code, ext="json3", *, translated=False):
    query = f"lang={code}" + ("&tlang=xx" if translated else "")
    return [{"ext": ext, "url": f"https://captions/{code}?{query}"}]


def json3(text):
    return json.dumps(
        {"events": [{"tStartMs": 0, "dDurationMs": 1000, "segs": [{"utf8": text}]}]}
    )


class FakeYdl:
    """Stands in for ``YoutubeDL``; the url names the caption track."""

    def __init__(self, info=None, *, error=None, payloads=None, warning=""):
        self.info, self.error, self.warning = info, error, warning
        self.payloads = payloads or {}
        self.options = {}
        self.requested = []

    def __call__(self, options):
        self.options = options
        return self

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return None

    def extract_info(self, url, download=True, process=True):
        assert download is False
        if self.warning:
            self.options["logger"].warning(self.warning)
        if self.error:
            raise self.error
        return self.info

    def urlopen(self, url):
        code = url.split("/")[-1].split("?")[0]
        self.requested.append(code)
        return io.BytesIO(self.payloads.get(code, json3(code)).encode())


class FakeApi:
    def __init__(self, transcripts=(), error=None):
        self.transcripts, self.error = transcripts, error
        self.calls = 0

    def __call__(self, proxy_config=None, http_client=None):
        self.proxy_config = proxy_config
        return self

    def list(self, video_id):
        self.calls += 1
        if self.error:
            raise self.error
        return self.transcripts


def api_track(code, *, generated=False, text="from api"):
    snippet = SimpleNamespace(start=1.0, duration=2.0, text=text)
    return SimpleNamespace(
        language_code=code,
        is_generated=generated,
        translation_languages=[SimpleNamespace(language_code="fr")],
        fetch=lambda: [snippet] if text else [],
    )


@pytest.fixture
def fakes(monkeypatch):
    def install(ydl, api=None):
        api = api or FakeApi(error=api_errors.TranscriptsDisabled(VIDEO))
        monkeypatch.setattr(youtube_client, "YoutubeDL", ydl)
        monkeypatch.setattr(youtube_client, "YouTubeTranscriptApi", api)
        return ydl, api

    return install


def fetch(fakes, info, language=None, api=None, **kwargs):
    ydl, _ = fakes(FakeYdl(info, **kwargs), api)
    return YouTubeClient().fetch_transcript(VIDEO, language), ydl


def failure(action):
    with pytest.raises(AppError) as caught:
        action()
    return caught.value


@pytest.mark.parametrize(
    ("subtitles", "captions", "language", "code", "source"),
    [
        ({"en": track("en")}, {"en-orig": track("en")}, None, "en", "manual"),
        ({}, {"de-orig": track("de"), "de": track("de")}, None, "de", "automatic"),
        ({"en": track("en")}, {"de-orig": track("de")}, None, "de", "automatic"),
        ({"de-DE": track("de-DE")}, {"de-orig": track("de")}, None, "de-DE", "manual"),
        ({"fr": track("fr"), "en": track("en")}, {}, None, "en", "manual"),
        ({"fr": track("fr")}, {}, None, "fr", "manual"),
        ({}, {"ja": track("ja"), "en": track("en", translated=True)}, None, "ja", "a"),
        ({"en-GB": track("en-GB")}, {"de-orig": track("de")}, "en", "en-GB", "manual"),
        ({"en-GB": track("a"), "en": track("en")}, {}, "en", "en", "manual"),
        ({"en": track("en")}, {"de-orig": track("de")}, "de", "de", "automatic"),
    ],
)
def test_track_selection(fakes, subtitles, captions, language, code, source):
    info = {"subtitles": subtitles, "automatic_captions": captions}
    transcript, ydl = fetch(fakes, info, language)
    assert transcript.language == code
    assert transcript.source.value.startswith(source)
    assert len(ydl.requested) == 1


def test_dubbed_video_picks_the_original_audio_track(fakes):
    info = {
        "automatic_captions": {"es-orig": track("es"), "en-orig": track("en")},
        "formats": [
            {"language": "es", "language_preference": -1},
            {"language": "en", "language_preference": 10},
        ],
    }
    assert fetch(fakes, info)[0].language == "en"


def test_live_chat_and_unusable_formats_are_ignored(fakes):
    info = {
        "subtitles": {"live_chat": track("live_chat"), "en": track("en", "ttml")},
        "automatic_captions": {"de-orig": track("de")},
    }
    assert fetch(fakes, info)[0].language == "de"


@pytest.mark.parametrize(
    ("ext", "payload"),
    [
        ("vtt", "WEBVTT\n\n00:00.000 --> 00:01.000\nhi\n"),
        ("srt", "1\n00:00:00,000 --> 00:00:01,000\nhi\n"),
    ],
)
def test_other_caption_formats(fakes, ext, payload):
    info = {"subtitles": {"en": track("en", ext)}}
    transcript, _ = fetch(fakes, info, payloads={"en": payload})
    assert transcript.segments == (Segment(0.0, 1.0, "hi"),)
    assert transcript.source is CaptionSource.MANUAL


@pytest.mark.parametrize(
    ("language", "fragment"),
    [("fr", "machine translation"), ("tlh", "No captions in 'tlh'")],
)
def test_translations_are_never_fetched(fakes, language, fragment):
    info = {
        "automatic_captions": {
            "de-orig": track("de"),
            "fr": track("fr", translated=True),
        }
    }
    ydl, _ = fakes(FakeYdl(info))
    error = failure(lambda: YouTubeClient().fetch_transcript(VIDEO, language))
    assert error.code is ErrorCode.NO_CAPTIONS
    assert fragment in error.message
    assert "de" in error.hint
    assert ydl.requested == []


@pytest.mark.parametrize(
    ("message", "code", "retryable"),
    [
        ("HTTP Error 429: Too Many Requests", ErrorCode.BLOCKED, True),
        ("Sign in to confirm you're not a bot", ErrorCode.BLOCKED, True),
        (
            "This content isn't available, try again later. rate-limited",
            ErrorCode.BLOCKED,
            True,
        ),
        ("A PO Token is required", ErrorCode.TOKEN_REQUIRED, False),
        ("Private video. Sign in", ErrorCode.UNAVAILABLE, False),
        ("Video unavailable. It has been removed", ErrorCode.UNAVAILABLE, False),
        ("Sign in to confirm your age", ErrorCode.UNAVAILABLE, False),
        ("Join this channel to get access", ErrorCode.UNAVAILABLE, False),
        ("Unable to extract player response", ErrorCode.UPSTREAM, True),
        ("failed to load cookies", ErrorCode.INVALID_INPUT, False),
    ],
)
def test_ytdlp_failures_map_to_codes(fakes, message, code, retryable):
    fakes(FakeYdl(error=DownloadError(f"ERROR: [youtube] x: {message}")))
    error = failure(lambda: YouTubeClient().fetch_video(VIDEO))
    assert (error.code, error.retryable) == (code, retryable)
    assert error.hint


def test_blocked_hint_suggests_importing(fakes):
    fakes(
        FakeYdl(error=DownloadError("HTTP Error 429")),
        FakeApi(error=api_errors.IpBlocked(VIDEO)),
    )
    error = failure(lambda: YouTubeClient().fetch_transcript(VIDEO))
    assert error.code is ErrorCode.BLOCKED
    assert "import a subtitle file" in error.hint


@pytest.mark.parametrize(
    ("raised", "code"),
    [
        (api_errors.IpBlocked(VIDEO), ErrorCode.BLOCKED),
        (api_errors.PoTokenRequired(VIDEO), ErrorCode.TOKEN_REQUIRED),
        (api_errors.VideoUnavailable(VIDEO), ErrorCode.UNAVAILABLE),
        (api_errors.AgeRestricted(VIDEO), ErrorCode.UNAVAILABLE),
        (api_errors.TranscriptsDisabled(VIDEO), ErrorCode.NO_CAPTIONS),
        (api_errors.YouTubeDataUnparsable(VIDEO), ErrorCode.UPSTREAM),
        (OSError("connection reset"), ErrorCode.UPSTREAM),
    ],
)
def test_fallback_diagnosis_replaces_a_vague_one(fakes, raised, code):
    fakes(FakeYdl(error=DownloadError("boom")), FakeApi(error=raised))
    assert failure(lambda: YouTubeClient().fetch_transcript(VIDEO)).code is code


def test_fallback_supplies_the_transcript(fakes):
    fakes(
        FakeYdl(error=DownloadError("HTTP Error 429")),
        FakeApi([api_track("de", generated=True), api_track("en")]),
    )
    transcript = YouTubeClient(proxy="http://proxy:1").fetch_transcript(VIDEO)
    assert (transcript.language, transcript.source) == ("de", CaptionSource.AUTOMATIC)
    assert transcript.segments == (Segment(1.0, 2.0, "from api"),)


def test_fallback_with_an_empty_track_keeps_the_first_error(fakes):
    fakes(FakeYdl({}), FakeApi([api_track("en", text="")]))
    error = failure(lambda: YouTubeClient().fetch_transcript(VIDEO))
    assert error.code is ErrorCode.NO_CAPTIONS


def test_unavailable_video_skips_the_fallback(fakes):
    _, api = fakes(FakeYdl(error=DownloadError("Private video")))
    failure(lambda: YouTubeClient().fetch_transcript(VIDEO))
    assert api.calls == 0


@pytest.mark.parametrize(
    ("kwargs", "code"),
    [
        ({"info": {}}, ErrorCode.NO_CAPTIONS),
        (
            {"info": {}, "warning": "subtitles require a PO Token"},
            ErrorCode.TOKEN_REQUIRED,
        ),
        (
            {"info": {"subtitles": {"en": track("en")}}, "payloads": {"en": ""}},
            ErrorCode.TOKEN_REQUIRED,
        ),
        (
            {"info": {"subtitles": {"en": track("en")}}, "payloads": {"en": "<html>"}},
            ErrorCode.UPSTREAM,
        ),
        ({"info": None}, ErrorCode.UPSTREAM),
    ],
)
def test_missing_or_broken_captions(fakes, kwargs, code):
    fakes(
        FakeYdl(**kwargs),
        FakeApi(error=api_errors.YouTubeDataUnparsable(VIDEO))
        if code is not ErrorCode.UPSTREAM
        else FakeApi(error=OSError()),
    )
    assert failure(lambda: YouTubeClient().fetch_transcript(VIDEO)).code is code


def test_checkpoint_runs_between_network_steps(fakes):
    calls = []
    fakes(
        FakeYdl(error=DownloadError("boom")),
        FakeApi([api_track("en")]),
    )
    YouTubeClient().fetch_transcript(VIDEO, checkpoint=lambda: calls.append(1))
    assert len(calls) == 3


def test_cancellation_stops_before_the_download(fakes):
    ydl, _ = fakes(FakeYdl({"subtitles": {"en": track("en")}}))
    calls = []

    def cancel():
        calls.append(1)
        if len(calls) > 1:
            raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        YouTubeClient().fetch_transcript(VIDEO, checkpoint=cancel)
    assert ydl.requested == []


def test_video_metadata(fakes):
    fakes(
        FakeYdl(
            {
                "title": "Zoo",
                "duration": 19,
                "uploader": "jawed",
                "chapters": [
                    {"title": "A", "start_time": 0, "end_time": 5},
                    {"start_time": 5, "end_time": 19},
                ],
                "subtitles": {"en": track("en")},
                "automatic_captions": {
                    "en-orig": track("en"),
                    "de": track("de", translated=True),
                },
            }
        )
    )
    video = YouTubeClient().fetch_video(VIDEO)
    assert (video.title, video.channel, video.duration) == ("Zoo", "jawed", 19.0)
    assert video.chapters == (Chapter("A", 0.0, 5.0), Chapter("Chapter 2", 5.0, 19.0))
    assert video.languages == ("en",)
    assert video.url.endswith(VIDEO)


def test_single_chapter_is_dropped(fakes):
    fakes(FakeYdl({"chapters": [{"title": "All", "start_time": 0}]}))
    assert YouTubeClient().fetch_video(VIDEO).chapters == ()


def test_playlist_keeps_order_and_skips_hidden_videos(fakes):
    entries = [
        {"id": "aaaaaaaaaaa", "title": "One"},
        {"id": "bbbbbbbbbbb", "title": "[Private video]"},
        None,
        {"id": "ccccccccccc"},
    ]
    ydl, _ = fakes(FakeYdl({"title": "Course", "entries": iter(entries)}))
    playlist = YouTubeClient().fetch_playlist(
        f"https://youtube.com/playlist?list={PLAYLIST}"
    )
    assert playlist.title == "Course"
    assert playlist.entries == (
        PlaylistEntry("aaaaaaaaaaa", "One"),
        PlaylistEntry("ccccccccccc", "ccccccccccc"),
    )
    assert ydl.options["extract_flat"] == "in_playlist"


def test_empty_playlist_is_unavailable(fakes):
    fakes(FakeYdl({"entries": []}))
    error = failure(lambda: YouTubeClient().fetch_playlist(PLAYLIST))
    assert error.code is ErrorCode.UNAVAILABLE


@pytest.mark.parametrize(
    "action",
    [
        lambda: YouTubeClient().fetch_video("../etc"),
        lambda: YouTubeClient().fetch_transcript("nope"),
        lambda: YouTubeClient().fetch_playlist(VIDEO),
        lambda: YouTubeClient().fetch_playlist("https://example.com/?list=PLx"),
    ],
)
def test_bad_input_never_reaches_the_network(fakes, action):
    ydl, _ = fakes(FakeYdl({}))
    assert failure(action).code is ErrorCode.INVALID_INPUT
    assert ydl.options == {}


def test_options_are_safe(fakes, tmp_path):
    cookies = tmp_path / "cookies.txt"
    cookies.write_text("# Netscape HTTP Cookie File\n", encoding="utf-8")
    ydl, _ = fakes(FakeYdl({}))
    YouTubeClient(cookie_file=cookies, proxy="http://p:1").fetch_video(VIDEO)
    options = ydl.options
    assert options["skip_download"]
    assert options["quiet"]
    assert options["logtostderr"]
    assert options["socket_timeout"] > 0
    assert options["retries"] <= 3
    assert options["proxy"] == "http://p:1"
    assert options["cookiefile"].getvalue().startswith("# Netscape")


def test_missing_cookie_file_is_reported(fakes, tmp_path):
    fakes(FakeYdl({}))
    client = YouTubeClient(cookie_file=tmp_path / "none.txt")
    assert failure(lambda: client.fetch_video(VIDEO)).code is ErrorCode.INVALID_INPUT


def test_ytdlp_messages_go_to_logging(fakes, caplog):
    ydl, _ = fakes(FakeYdl({}))
    YouTubeClient().fetch_video(VIDEO)
    logger = ydl.options["logger"]
    with caplog.at_level(logging.DEBUG, logger=youtube_client.__name__):
        logger.debug("one")
        logger.error("two")
        logger.warning("three")
    assert [record.levelname for record in caplog.records] == [
        "DEBUG",
        "DEBUG",
        "WARNING",
    ]


@pytest.mark.parametrize(
    ("found", "installed", "expected"),
    [("/bin/deno", True, "deno"), (None, True, "node"), (None, False, "deno")],
)
def test_js_runtime_choice(monkeypatch, tmp_path, found, installed, expected):
    node = tmp_path / ("node.exe" if youtube_client.os.name == "nt" else "bin/node")
    node.parent.mkdir(exist_ok=True)
    node.touch()
    spec = SimpleNamespace(origin=str(tmp_path / "__init__.py")) if installed else None
    monkeypatch.setattr(youtube_client.shutil, "which", lambda *a, **k: found)
    monkeypatch.setattr(youtube_client.importlib.util, "find_spec", lambda name: spec)
    assert list(youtube_client._js_runtimes()) == [expected]


def test_fallback_requests_have_a_timeout(monkeypatch):
    seen = {}
    monkeypatch.setattr(
        youtube_client.requests.Session, "request", lambda self, *a, **k: seen.update(k)
    )
    youtube_client._TimeoutSession().get("https://example.invalid")
    assert seen["timeout"] > 0


def test_unknown_spoken_language_prefers_english_over_list_order(fakes):
    # A talk with translated subtitles repeats them as untranslated captions.
    captions = {code: track(code) for code in ("ar", "bg", "en")}
    info = {"subtitles": captions, "automatic_captions": captions}

    transcript, _ = fetch(fakes, info)

    assert (transcript.language, transcript.source.value) == ("en", "manual")
