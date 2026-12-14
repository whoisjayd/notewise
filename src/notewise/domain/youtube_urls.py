"""Parse YouTube URLs and bare ids without touching the network."""

import re
from dataclasses import dataclass
from urllib.parse import parse_qs, urlparse

from notewise.domain.errors import AppError, ErrorCode


_VIDEO_ID = re.compile(r"[0-9A-Za-z_-]{11}")
_PLAYLIST_ID = re.compile(r"(PL|UU|LL|FL|RD|UL|OLAK5uy_)[0-9A-Za-z_-]{10,}")
_HOSTS = ("youtube.com", "youtube-nocookie.com", "youtu.be")
_PATH_PREFIXES = ("embed", "v", "shorts", "live")


@dataclass(frozen=True, slots=True)
class YouTubeReference:
    """A video, a playlist, or a video opened inside a playlist."""

    video_id: str | None = None
    playlist_id: str | None = None


def is_video_id(value: str) -> bool:
    """Return True for an 11-character video id."""
    return _VIDEO_ID.fullmatch(value) is not None


def watch_url(video_id: str) -> str:
    """Return the canonical watch URL."""
    return f"https://www.youtube.com/watch?v={video_id}"


def playlist_url(playlist_id: str) -> str:
    """Return the canonical playlist URL."""
    return f"https://www.youtube.com/playlist?list={playlist_id}"


def parse_reference(value: str) -> YouTubeReference:
    """Read a URL (with or without a scheme) or a bare video or playlist id."""
    text = value.strip()
    if is_video_id(text):
        return YouTubeReference(video_id=text)
    if _PLAYLIST_ID.fullmatch(text):
        return YouTubeReference(playlist_id=text)

    try:
        parsed = urlparse(text if "://" in text else f"https://{text}")
        host = (parsed.hostname or "").lower()
    except ValueError as error:
        # Unbalanced IPv6 brackets and look-alike characters in the host.
        raise _invalid(value) from error
    if parsed.scheme not in {"http", "https"} or not any(
        host == known or host.endswith(f".{known}") for known in _HOSTS
    ):
        raise _invalid(value)

    query = parse_qs(parsed.query)
    video_id = _video_id_from(host, parsed.path, query)
    if video_id is not None and not is_video_id(video_id):
        video_id = None
    playlist_id = query.get("list", [None])[0]
    if playlist_id is not None and not re.fullmatch(r"[0-9A-Za-z_-]+", playlist_id):
        playlist_id = None
    if video_id is None and playlist_id is None:
        raise _invalid(value)
    return YouTubeReference(video_id=video_id, playlist_id=playlist_id)


def _video_id_from(host: str, path: str, query: dict[str, list[str]]) -> str | None:
    segments = [segment for segment in path.split("/") if segment]
    if host == "youtu.be" or host.endswith(".youtu.be"):
        if segments[:1] == ["live"]:
            segments = segments[1:]
        return segments[0] if segments else None
    if segments[:1] == ["watch"]:
        return query.get("v", [None])[0]
    if len(segments) > 1 and segments[0] in _PATH_PREFIXES:
        return segments[1]
    return None


def _invalid(value: str) -> AppError:
    return AppError(
        ErrorCode.INVALID_INPUT,
        f"Not a YouTube video or playlist: {value[:200]}",
        hint="Pass a watch, youtu.be, shorts or playlist URL, or a video id.",
    )
