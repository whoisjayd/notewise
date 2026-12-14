"""Metadata and captions from YouTube: yt-dlp, then youtube-transcript-api."""

import importlib.util
import io
import logging
import os
import shutil
import sysconfig
from collections.abc import Callable, Generator, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse
from xml.etree.ElementTree import ParseError

import requests
from youtube_transcript_api import YouTubeTranscriptApi
from youtube_transcript_api import _errors as api_errors
from youtube_transcript_api.proxies import GenericProxyConfig
from yt_dlp import YoutubeDL
from yt_dlp.utils import YoutubeDLError

from notewise.domain.errors import AppError, ErrorCode
from notewise.domain.interfaces import Checkpoint, no_checkpoint
from notewise.domain.models import (
    CaptionSource,
    Chapter,
    Playlist,
    PlaylistEntry,
    Segment,
    Transcript,
    VideoInfo,
)
from notewise.domain.subtitle_parsing import parse_json3, parse_subtitles
from notewise.domain.youtube_urls import (
    is_video_id,
    parse_reference,
    playlist_url,
    watch_url,
)


_log = logging.getLogger(__name__)

_TIMEOUT_SECONDS = 20
_RETRIES = 2
_CAPTION_FORMATS = ("json3", "vtt", "srt")
_ORIGINAL_SUFFIX = "-orig"
_HIDDEN_TITLES = ("[Private video]", "[Deleted video]")
_FALLBACK_CODES = {
    ErrorCode.NO_CAPTIONS,
    ErrorCode.BLOCKED,
    ErrorCode.TOKEN_REQUIRED,
    ErrorCode.UPSTREAM,
}
# Checked in this order: a rate limit is often worded as unavailability.
_MARKERS = (
    (
        ErrorCode.BLOCKED,
        ("http error 429", "too many requests", "not a bot", "rate-limited", "captcha"),
    ),
    (ErrorCode.TOKEN_REQUIRED, ("po token", "po_token")),
    (
        ErrorCode.UNAVAILABLE,
        (
            "private video",
            "is private",
            "video unavailable",
            "video is unavailable",
            "not available",
            "no longer available",
            "in your country",
            "has been removed",
            "has been terminated",
            "does not exist",
            "unviewable",
            "members-only",
            "members on level",
            "join this channel",
            "confirm your age",
            "age-restricted",
            "premieres in",
            "live event will begin",
        ),
    ),
)
_IMPORT_HINT = "or import a subtitle file (.srt or .vtt) or pasted transcript instead."
_FAILURES = {
    ErrorCode.BLOCKED: (
        "YouTube is blocking requests from this network.",
        f"Wait a while, set a cookie file or proxy, {_IMPORT_HINT}",
    ),
    ErrorCode.TOKEN_REQUIRED: (
        "YouTube requires a proof-of-origin token for these captions.",
        f"Update yt-dlp, {_IMPORT_HINT}",
    ),
    ErrorCode.UNAVAILABLE: (
        "This video or playlist is private, removed or restricted.",
        f"Check the link, set a cookie file with access, {_IMPORT_HINT}",
    ),
    ErrorCode.NO_CAPTIONS: (
        "This video has no captions.",
        "Import a subtitle file or pasted transcript instead.",
    ),
    ErrorCode.UPSTREAM: (
        "YouTube could not be read.",
        f"Retry, update yt-dlp, {_IMPORT_HINT}",
    ),
}

_Loader = Callable[[], tuple[Segment, ...]]
_Choice = tuple[str, CaptionSource, _Loader]


@dataclass(frozen=True, slots=True)
class _Catalog:
    """The caption tracks of one video, whichever library listed them."""

    manual: Mapping[str, _Loader]
    automatic: Mapping[str, _Loader]
    translated: frozenset[str] = frozenset()
    original: str | None = None


class YouTubeClient:
    """``TranscriptProvider`` backed by yt-dlp. Never downloads media."""

    def __init__(
        self, cookie_file: Path | None = None, proxy: str | None = None
    ) -> None:
        self._cookie_file = cookie_file
        self._proxy = proxy

    def fetch_video(self, video_id: str) -> VideoInfo:
        _require_video_id(video_id)
        with self._ytdlp() as (ydl, _):
            info = _extract(ydl, watch_url(video_id), process=False)
        catalog = _ytdlp_catalog(ydl, info)
        return VideoInfo(
            video_id=video_id,
            title=_text(info.get("title")) or video_id,
            url=watch_url(video_id),
            duration=_number(info.get("duration")),
            channel=_text(info.get("channel")) or _text(info.get("uploader")),
            chapters=_chapters(info.get("chapters")),
            languages=tuple(dict.fromkeys([*catalog.manual, *catalog.automatic])),
        )

    def fetch_transcript(
        self,
        video_id: str,
        language: str | None = None,
        checkpoint: Checkpoint = no_checkpoint,
    ) -> Transcript:
        _require_video_id(video_id)
        checkpoint()
        try:
            return self._from_ytdlp(video_id, language, checkpoint)
        except AppError as error:
            if error.code not in _FALLBACK_CODES:
                raise
            primary = error
        checkpoint()
        _log.info("yt-dlp failed (%s); trying the fallback", primary.code)
        try:
            return self._from_transcript_api(video_id, language, checkpoint)
        except AppError as error:
            _log.info("Fallback failed (%s)", error.code)
            # The first diagnosis is the better one unless it was only "something".
            raise (error if primary.code is ErrorCode.UPSTREAM else primary) from error

    def fetch_playlist(self, url: str) -> Playlist:
        playlist_id = parse_reference(url).playlist_id
        if playlist_id is None:
            raise AppError(
                ErrorCode.INVALID_INPUT,
                "The URL does not name a playlist.",
                hint="Pass a URL with a list= parameter, or a playlist id.",
            )
        with self._ytdlp(extract_flat="in_playlist") as (ydl, _):
            info = _extract(ydl, playlist_url(playlist_id), process=True)
            entries = tuple(_playlist_entries(info.get("entries")))
        if not entries:
            raise _failure(ErrorCode.UNAVAILABLE)
        return Playlist(
            playlist_id=playlist_id,
            title=_text(info.get("title")) or playlist_id,
            entries=entries,
        )

    def _from_ytdlp(
        self, video_id: str, language: str | None, checkpoint: Checkpoint
    ) -> Transcript:
        with self._ytdlp() as (ydl, messages):
            info = _extract(ydl, watch_url(video_id), process=False)
            checkpoint()
            try:
                code, source, load = _select(_ytdlp_catalog(ydl, info), language)
            except AppError as error:
                if messages.token_required:
                    raise _failure(ErrorCode.TOKEN_REQUIRED) from error
                raise
            return Transcript(video_id, code, source, load())

    def _from_transcript_api(
        self, video_id: str, language: str | None, checkpoint: Checkpoint
    ) -> Transcript:
        proxy = (
            GenericProxyConfig(http_url=self._proxy, https_url=self._proxy)
            if self._proxy
            else None
        )
        try:
            with _TimeoutSession() as session:
                api = YouTubeTranscriptApi(proxy_config=proxy, http_client=session)
                catalog = _api_catalog(list(api.list(video_id)))
                checkpoint()
                code, source, load = _select(catalog, language)
                return Transcript(video_id, code, source, load())
        except (
            api_errors.YouTubeTranscriptApiException,
            OSError,
            ValueError,
            KeyError,
            ParseError,
        ) as error:
            raise _failure(_api_error_code(error)) from error

    @contextmanager
    def _ytdlp(self, **extra: object) -> Generator[tuple[YoutubeDL, "_YtdlpLogger"]]:
        messages = _YtdlpLogger()
        options: dict[str, Any] = {
            "quiet": True,
            "noprogress": True,
            "logtostderr": True,
            "logger": messages,
            "skip_download": True,
            # Makes yt-dlp warn about PO-token caption skips; nothing is written.
            "writesubtitles": True,
            "socket_timeout": _TIMEOUT_SECONDS,
            "retries": _RETRIES,
            "extractor_retries": _RETRIES,
            "js_runtimes": _js_runtimes(),
            **extra,
        }
        if self._proxy:
            options["proxy"] = self._proxy
        if self._cookie_file:
            # A stream, so that yt-dlp never rewrites the user's cookie file.
            options["cookiefile"] = io.StringIO(_read_cookies(self._cookie_file))
        try:
            with YoutubeDL(options) as ydl:
                yield ydl, messages
        except (YoutubeDLError, OSError) as error:
            raise _failure(_ytdlp_error_code(error)) from error


class _YtdlpLogger:
    """Send yt-dlp's messages to stdlib logging and remember token warnings."""

    def __init__(self) -> None:
        self.token_required = False

    def debug(self, message: str) -> None:
        _log.debug("yt-dlp: %s", message)

    info = debug
    # Errors are raised as well, so logging them loudly would repeat them.
    error = debug

    def warning(self, message: str) -> None:
        if "po token" in message.lower() and "subtitle" in message.lower():
            self.token_required = True
        _log.warning("yt-dlp: %s", message)


class _TimeoutSession(requests.Session):
    """youtube-transcript-api sets no timeout of its own."""

    def request(self, *args: Any, **kwargs: Any) -> requests.Response:  # noqa: ANN401
        kwargs.setdefault("timeout", _TIMEOUT_SECONDS)
        return super().request(*args, **kwargs)


def _extract(ydl: YoutubeDL, url: str, *, process: bool) -> Mapping[str, Any]:
    info = ydl.extract_info(url, download=False, process=process)
    if not isinstance(info, Mapping):
        raise _failure(ErrorCode.UPSTREAM)
    return info


def _js_runtimes() -> dict[str, dict[str, str]]:
    """Prefer deno; use the bundled Node where deno has no build."""
    search = os.pathsep.join(
        [sysconfig.get_path("scripts"), os.environ.get("PATH", "")]
    )
    if shutil.which("deno", path=search) is None:
        spec = importlib.util.find_spec("nodejs_wheel")
        if spec and spec.origin:
            name = "node.exe" if os.name == "nt" else "bin/node"
            node = Path(spec.origin).parent / name
            if node.is_file():
                return {"node": {"path": str(node)}}
    return {"deno": {}}


def _read_cookies(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise _bad_cookies() from error


def _bad_cookies() -> AppError:
    return AppError(
        ErrorCode.INVALID_INPUT,
        "The cookie file could not be read.",
        hint="Export cookies in Netscape format, or unset the cookie file.",
    )


def _failure(code: ErrorCode) -> AppError:
    if code is ErrorCode.INVALID_INPUT:
        return _bad_cookies()
    message, hint = _FAILURES[code]
    retryable = code in {ErrorCode.BLOCKED, ErrorCode.UPSTREAM}
    return AppError(code, message, hint=hint, retryable=retryable)


def _ytdlp_error_code(error: Exception) -> ErrorCode:
    text = str(error).lower()
    if "failed to load cookies" in text:
        return ErrorCode.INVALID_INPUT
    for code, markers in _MARKERS:
        if any(marker in text for marker in markers):
            return code
    return ErrorCode.UPSTREAM


def _api_error_code(error: Exception) -> ErrorCode:
    match error:
        case api_errors.RequestBlocked():
            return ErrorCode.BLOCKED
        case api_errors.PoTokenRequired():
            return ErrorCode.TOKEN_REQUIRED
        case (
            api_errors.VideoUnavailable()
            | api_errors.VideoUnplayable()
            | api_errors.AgeRestricted()
            | api_errors.InvalidVideoId()
        ):
            return ErrorCode.UNAVAILABLE
        case api_errors.TranscriptsDisabled() | api_errors.NoTranscriptFound():
            return ErrorCode.NO_CAPTIONS
        case _:
            return ErrorCode.UPSTREAM


def _select(catalog: _Catalog, language: str | None) -> _Choice:
    """Pick the requested track, else the spoken language, manual before automatic."""
    if not catalog.manual and not catalog.automatic:
        raise _failure(ErrorCode.NO_CAPTIONS)
    if language is not None:
        if choice := _match(catalog, language):
            return choice
        raise _missing_language(catalog, language)
    for preferred in (catalog.original, "en"):
        if preferred and (choice := _match(catalog, preferred)):
            return choice
    source = CaptionSource.MANUAL if catalog.manual else CaptionSource.AUTOMATIC
    code, load = next(iter((catalog.manual or catalog.automatic).items()))
    return code, source, load


def _match(catalog: _Catalog, language: str) -> _Choice | None:
    for source, tracks in (
        (CaptionSource.MANUAL, catalog.manual),
        (CaptionSource.AUTOMATIC, catalog.automatic),
    ):
        # An exact code wins over a regional variant of it.
        for code in sorted(tracks, key=lambda code: code.lower() != language.lower()):
            if _same_language(code, language):
                return code, source, tracks[code]
    return None


def _same_language(left: str, right: str) -> bool:
    """Treat ``en`` and ``en-GB`` as the same, but not ``zh-Hans`` and ``zh-Hant``."""
    a, b = left.lower(), right.lower()
    return a == b or a.startswith(f"{b}-") or b.startswith(f"{a}-")


def _missing_language(catalog: _Catalog, language: str) -> AppError:
    available = ", ".join(dict.fromkeys([*catalog.manual, *catalog.automatic]))
    if any(_same_language(code, language) for code in catalog.translated):
        return AppError(
            ErrorCode.NO_CAPTIONS,
            f"Only a machine translation exists for '{language}'.",
            hint=f"Omit the language, use the original captions ({available}) "
            "and translate while writing.",
        )
    return AppError(
        ErrorCode.NO_CAPTIONS,
        f"No captions in '{language}'.",
        hint=f"Available: {available}. Omit the language for the original.",
    )


def _ytdlp_catalog(ydl: YoutubeDL, info: Mapping[str, Any]) -> _Catalog:
    subtitles = _tracks(info.get("subtitles"))
    captions = _tracks(info.get("automatic_captions"))
    spoken = {
        code.removesuffix(_ORIGINAL_SUFFIX): formats
        for code, formats in captions.items()
        if code.endswith(_ORIGINAL_SUFFIX)
    } or {
        code: formats
        for code, formats in captions.items()
        if not any(_is_translation(entry) for entry in formats)
    }
    translated = frozenset(
        code
        for code in captions
        if not code.endswith(_ORIGINAL_SUFFIX) and code not in spoken
    )
    return _Catalog(
        manual=_loaders(ydl, subtitles),
        automatic=_loaders(ydl, spoken),
        translated=translated,
        original=_original_language(info, list(spoken)),
    )


def _original_language(info: Mapping[str, Any], spoken: list[str]) -> str | None:
    """Return the spoken language, or None when the video does not say.

    Several untranslated tracks are dubs or copies of the written subtitles, and
    their order says nothing about which one was spoken.
    """
    formats = _mappings(info.get("formats"))
    preferred = max(
        (entry for entry in formats if _text(entry.get("language"))),
        key=lambda entry: _number(entry.get("language_preference")),
        default={},
    )
    audio = _text(preferred.get("language"))
    if audio and (not spoken or any(_same_language(code, audio) for code in spoken)):
        return audio
    return spoken[0] if len(spoken) == 1 else None


def _tracks(value: object) -> dict[str, list[Mapping[str, Any]]]:
    if not isinstance(value, Mapping):
        return {}
    return {
        str(code): formats
        for code, entries in value.items()
        if code != "live_chat" and (formats := _mappings(entries))
    }


def _is_translation(entry: Mapping[str, Any]) -> bool:
    return "tlang" in parse_qs(urlparse(_text(entry.get("url"))).query)


def _loaders(
    ydl: YoutubeDL, tracks: Mapping[str, list[Mapping[str, Any]]]
) -> dict[str, _Loader]:
    loaders: dict[str, _Loader] = {}
    for code, formats in tracks.items():
        urls = {_text(entry.get("ext")): _text(entry.get("url")) for entry in formats}
        for ext in _CAPTION_FORMATS:
            if urls.get(ext):
                loaders[code] = partial(_download, ydl, urls[ext], ext)
                break
    return loaders


def _download(ydl: YoutubeDL, url: str, ext: str) -> tuple[Segment, ...]:
    with ydl.urlopen(url) as response:
        payload = response.read().decode("utf-8", errors="replace")
    # YouTube answers 200 with an empty body when it wants a PO token.
    if not payload.strip():
        raise _failure(ErrorCode.TOKEN_REQUIRED)
    try:
        return parse_json3(payload) if ext == "json3" else parse_subtitles(payload)
    except AppError as error:
        raise _failure(ErrorCode.UPSTREAM) from error


def _api_catalog(transcripts: list[Any]) -> _Catalog:
    manual = {
        item.language_code: partial(_api_segments, item)
        for item in transcripts
        if not item.is_generated
    }
    automatic = {
        item.language_code: partial(_api_segments, item)
        for item in transcripts
        if item.is_generated
    }
    translated = frozenset(
        language.language_code
        for item in transcripts
        for language in item.translation_languages
    )
    return _Catalog(manual, automatic, translated, next(iter(automatic), None))


def _api_segments(transcript: Any) -> tuple[Segment, ...]:  # noqa: ANN401
    segments = tuple(
        Segment(float(snippet.start), float(snippet.duration), text)
        for snippet in transcript.fetch()
        if (text := " ".join(snippet.text.split()))
    )
    if not segments:
        raise _failure(ErrorCode.UPSTREAM)
    return segments


def _require_video_id(video_id: str) -> None:
    if not is_video_id(video_id):
        raise AppError(
            ErrorCode.INVALID_INPUT,
            "Not a YouTube video id.",
            hint="Pass the 11-character id from the video URL.",
        )


def _chapters(value: object) -> tuple[Chapter, ...]:
    chapters = tuple(
        Chapter(
            title=_text(entry.get("title")) or f"Chapter {number}",
            start=_number(entry.get("start_time")),
            end=_number(entry.get("end_time")) or None,
        )
        for number, entry in enumerate(_mappings(value), start=1)
    )
    # A single chapter is the whole video, not a structure.
    return chapters if len(chapters) > 1 else ()


def _playlist_entries(value: Any) -> Iterator[PlaylistEntry]:  # noqa: ANN401
    for entry in value or ():
        if not isinstance(entry, Mapping):
            continue
        video_id = _text(entry.get("id"))
        title = _text(entry.get("title"))
        if is_video_id(video_id) and title not in _HIDDEN_TITLES:
            yield PlaylistEntry(video_id, title or video_id)


def _mappings(value: object) -> list[Mapping[str, Any]]:
    if not isinstance(value, list | tuple):
        return []
    return [entry for entry in value if isinstance(entry, Mapping)]


def _text(value: object) -> str:
    return value if isinstance(value, str) else ""


def _number(value: object) -> float:
    return float(value) if isinstance(value, int | float) else 0.0
