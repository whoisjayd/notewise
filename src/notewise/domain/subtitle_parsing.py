"""Turn SRT, VTT, plain text and YouTube json3 captions into segments."""

import json
import math
import re
from collections.abc import Iterator
from html import unescape

from notewise.domain.errors import AppError, ErrorCode
from notewise.domain.models import Segment


_TIME = r"(?:(\d{1,4}):)?(\d{1,2}):(\d{2})(?:[.,](\d{1,3}))?"
_TIMING = re.compile(rf"\s*{_TIME}\s*-->\s*{_TIME}(?:\s.*)?")
# Only known markup is removed, so literal text such as "List<String>" stays.
_TAG = re.compile(
    r"</?(?:b|i|u|s|c|v|em|strong|font|lang|ruby|rt)(?:[\s.][^<>]*)?/?>"
    r"|<\d[\d:.]*>"
    r"|\{\\[^{}]*\}",
    re.IGNORECASE,
)
# Inline word timing marks YouTube's rolling automatic captions.
_WORD_TIMING = re.compile(r"<\d{2}:\d{2}:\d{2}\.\d{3}>|<c[.>]")

_Cue = tuple[float, float, list[str]]


def parse_subtitles(text: str) -> tuple[Segment, ...]:
    """Read SRT, VTT or plain text.

    Args:
        text: The content of a subtitle or transcript file.

    Returns:
        One segment per cue, or per line of plain text with zero times.

    Raises:
        AppError: ``INVALID_INPUT`` when there is no readable speech.
    """
    lines = text.removeprefix("﻿").replace("\r\n", "\n").replace("\r", "\n")
    rows = lines.split("\n")
    is_vtt = rows[0].startswith("WEBVTT")
    try:
        if is_vtt or any(_TIMING.fullmatch(row) for row in rows):
            rolling = is_vtt and _WORD_TIMING.search(lines) is not None
            segments = tuple(_timed_segments(_cues(rows), rolling=rolling))
        else:
            segments = tuple(
                Segment(0.0, 0.0, line)
                for row in rows
                if (line := _collapse(unescape(row)))
            )
    except ValueError as error:
        # html.unescape rejects absurdly long numeric character references.
        raise _invalid("The subtitle text could not be decoded.") from error
    return _require(segments)


def parse_json3(payload: str) -> tuple[Segment, ...]:
    """Read YouTube's json3 caption format.

    Args:
        payload: The raw response body.

    Returns:
        One segment per caption event that carries text.

    Raises:
        AppError: ``INVALID_INPUT`` when the payload is not usable json3.
    """
    try:
        data = json.loads(payload)
        events = data.get("events") if isinstance(data, dict) else None
        if not isinstance(events, list):
            raise _invalid("The caption data has no events.")
        segments = tuple(filter(None, map(_json3_segment, events)))
    except (ValueError, OverflowError, RecursionError) as error:
        raise _invalid("The caption data is not valid json3.") from error
    return _require(segments)


def _json3_segment(event: object) -> Segment | None:
    if not isinstance(event, dict) or not isinstance(event.get("segs"), list):
        return None
    pieces = (seg.get("utf8") for seg in event["segs"] if isinstance(seg, dict))
    text = _clean("".join(piece for piece in pieces if isinstance(piece, str)))
    if not text:
        return None
    return Segment(
        _seconds(event.get("tStartMs")), _seconds(event.get("dDurationMs")), text
    )


def _seconds(milliseconds: object) -> float:
    if not isinstance(milliseconds, int | float):
        return 0.0
    value = float(milliseconds) / 1000
    return value if math.isfinite(value) and value > 0 else 0.0


def _cues(rows: list[str]) -> Iterator[_Cue]:
    """Yield the start, end and raw text lines of every timed block."""
    cue: _Cue | None = None
    for row in rows:
        timing = _TIMING.fullmatch(row)
        if timing:
            if cue:
                # SRT without blank separators leaves the next cue number behind.
                if cue[2] and cue[2][-1].strip().isdigit():
                    cue[2].pop()
                yield cue
            groups = timing.groups()
            cue = (_clock(groups[:4]), _clock(groups[4:]), [])
        elif cue and row:
            # A whitespace-only row is part of the cue in YouTube's VTT.
            cue[2].append(row)
        elif cue:
            yield cue
            cue = None
    if cue:
        yield cue


def _clock(groups: tuple[str | None, ...]) -> float:
    hours, minutes, seconds, fraction = (group or "0" for group in groups)
    whole = int(hours) * 3600 + int(minutes) * 60 + int(seconds)
    return whole + int(fraction.ljust(3, "0")) / 1000


def _timed_segments(cues: Iterator[_Cue], *, rolling: bool) -> Iterator[Segment]:
    shown: list[str] = []
    for start, end, rows in cues:
        lines = [line for row in rows if (line := _clean(row))]
        fresh = lines[_overlap(shown, lines) :] if rolling else lines
        shown = lines
        if fresh:
            yield Segment(start, round(max(end - start, 0.0), 3), " ".join(fresh))


def _overlap(previous: list[str], current: list[str]) -> int:
    """Count the leading lines of ``current`` still on screen from ``previous``."""
    for size in range(min(len(previous), len(current)), 0, -1):
        if previous[-size:] == current[:size]:
            return size
    return 0


def _clean(raw: str) -> str:
    # Tags go first, so that escaped angle brackets survive as text.
    return _collapse(unescape(_TAG.sub("", raw)))


def _collapse(text: str) -> str:
    # Lone surrogates cannot be encoded later, so they are replaced here.
    return " ".join(text.encode(errors="replace").decode().split())


def _require(segments: tuple[Segment, ...]) -> tuple[Segment, ...]:
    if not segments:
        raise _invalid("No caption text was found.")
    return segments


def _invalid(message: str) -> AppError:
    return AppError(
        ErrorCode.INVALID_INPUT,
        message,
        hint="Provide an SRT, VTT or plain-text transcript with speech in it.",
    )
