"""Split a transcript into parts that each fit in one tool result."""

from collections.abc import Iterator, Sequence
from dataclasses import dataclass

from notewise.domain.models import Chapter, Part, Segment


# Below the 20 KiB at which Copilot CLI truncates, leaving room for metadata.
MAX_PART_BYTES = 14_000
_SENTENCE_END = (".", "?", "!", "\u3002", "\uff1f", "\uff01", "\u2026")
# A pause longer than this adds no more weight to a cut.
_MAX_PAUSE = 3.0
_SENTENCE_BONUS = 1.5
# How much distance from an equal share costs, against a natural break.
_SHARE_WEIGHT = 8.0
_INTRODUCTION = "Introduction"


def format_timestamp(seconds: float) -> str:
    """Format seconds as m:ss or h:mm:ss."""
    minutes, secs = divmod(int(seconds), 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


def build_parts(
    segments: Sequence[Segment],
    chapters: Sequence[Chapter] = (),
    *,
    title: str = "Notes",
    max_bytes: int = MAX_PART_BYTES,
) -> tuple[Part, ...]:
    """Group segments by chapter, splitting long ones. No segment is dropped."""
    timed = any(segment.start or segment.duration for segment in segments)
    parts: list[Part] = []
    for heading, group in _group_by_chapter(segments, chapters if timed else (), title):
        slices = list(_split(group, max_bytes, timed=timed))
        for number, (lines, start, end) in enumerate(slices, start=1):
            suffix = f" ({number})" if len(slices) > 1 else ""
            parts.append(
                Part(
                    index=len(parts) + 1,
                    title=f"{heading}{suffix}",
                    start=start,
                    end=end,
                    text="\n".join(lines),
                )
            )
    return tuple(parts)


def _group_by_chapter(
    segments: Sequence[Segment], chapters: Sequence[Chapter], title: str
) -> Iterator[tuple[str, list[Segment]]]:
    ordered = sorted(chapters, key=lambda chapter: chapter.start)
    if not ordered:
        yield title, list(segments)
        return
    # Speech before the first chapter gets its own group instead of being lost.
    if ordered[0].start > 0:
        ordered.insert(0, Chapter(_INTRODUCTION, 0.0))
    groups: list[list[Segment]] = [[] for _ in ordered]
    for segment in segments:
        position = 0
        while (
            position + 1 < len(ordered) and segment.start >= ordered[position + 1].start
        ):
            position += 1
        groups[position].append(segment)
    for chapter, group in zip(ordered, groups, strict=True):
        if group:
            yield chapter.title, group


@dataclass(frozen=True, slots=True)
class _Line:
    """One transcript line as the agent will read it."""

    text: str
    start: float
    end: float
    size: int
    # What makes a cut after this line natural: a pause, and a finished sentence.
    quality: float


def _split(
    segments: Sequence[Segment], max_bytes: int, *, timed: bool
) -> Iterator[tuple[list[str], float, float]]:
    """Cut a run of segments into parts of similar size, at natural breaks."""
    lines = _lines(segments, max_bytes, timed=timed)
    if not lines:
        return
    for first, last in _slices(lines, max_bytes):
        chosen = lines[first:last]
        yield [line.text for line in chosen], chosen[0].start, chosen[-1].end


def _lines(segments: Sequence[Segment], max_bytes: int, *, timed: bool) -> list[_Line]:
    lines: list[_Line] = []
    for number, segment in enumerate(segments):
        prefix = f"[{format_timestamp(segment.start)}] " if timed else ""
        end = segment.start + segment.duration
        following = segments[number + 1].start if number + 1 < len(segments) else end
        pieces = list(_fit(segment.text, max_bytes - len(prefix) - 1))
        for position, text in enumerate(pieces):
            line = f"{prefix}{text}"
            # Cutting inside one caption is a last resort: score it zero.
            last = position == len(pieces) - 1
            quality = _break_quality(text, max(following - end, 0.0)) if last else 0.0
            lines.append(
                _Line(line, segment.start, end, len(line.encode()) + 1, quality)
            )
    return lines


def _break_quality(text: str, pause: float) -> float:
    """Score a cut after ``text``: a long pause and a finished sentence are best."""
    finished = text.rstrip().endswith(_SENTENCE_END)
    return min(pause, _MAX_PAUSE) + (_SENTENCE_BONUS if finished else 0.0)


def _slices(lines: Sequence[_Line], max_bytes: int) -> Iterator[tuple[int, int]]:
    """Yield (first, end) line indexes for parts of nearly equal size.

    The part count is the fewest that fit in order. Each cut then moves to the
    best break near where an equal share would end, keeping every part within
    ``max_bytes`` and the rest still able to fit in the parts that remain.
    """
    prefix = [0]
    for line in lines:
        prefix.append(prefix[-1] + line.size)
    reach = _reach(prefix, max_bytes)
    # needed[i]: the fewest parts that hold lines[i:].
    needed = [0] * (len(lines) + 1)
    for index in range(len(lines) - 1, -1, -1):
        needed[index] = 1 + needed[reach[index]]
    count = needed[0]
    first = 0
    for cut in range(1, count):
        share = prefix[-1] / count
        ideal = share * cut
        candidates = [
            end
            for end in range(first + 1, reach[first] + 1)
            if needed[end] <= count - cut
        ]
        end = max(
            candidates, key=lambda end: _cut_score(lines, prefix, end, ideal, share)
        )
        yield first, end
        first = end
    yield first, len(lines)


def _reach(prefix: Sequence[int], max_bytes: int) -> list[int]:
    """For each start, the furthest end that keeps a part within ``max_bytes``."""
    ends: list[int] = []
    end = 0
    for start in range(len(prefix) - 1):
        end = max(end, start + 1)
        while end + 1 < len(prefix) and prefix[end + 1] - prefix[start] <= max_bytes:
            end += 1
        ends.append(end)
    return ends


def _cut_score(
    lines: Sequence[_Line], prefix: Sequence[int], end: int, ideal: float, share: float
) -> float:
    """Prefer a natural break, but not at the cost of a very uneven part.

    ``share`` is the size of an equal part. The penalty grows with the square
    of the miss, so a small miss for a good break is cheap and a large one never pays.
    """
    miss = abs(prefix[end] - ideal) / max(share, 1.0)
    return lines[end - 1].quality - _SHARE_WEIGHT * miss * miss


def _fit(text: str, limit: int) -> Iterator[str]:
    """Yield ``text`` in pieces of at most ``limit`` bytes, breaking between words."""
    words = text.split()
    current = ""
    for token in words:
        word = token
        candidate = f"{current} {word}" if current else word
        if len(candidate.encode()) <= limit:
            current = candidate
            continue
        if current:
            yield current
        # A single token longer than the limit (unspaced scripts) is cut by character.
        while len(word.encode()) > limit:
            head = word.encode()[:limit].decode(errors="ignore")
            yield head
            word = word[len(head) :]
        current = word
    if current:
        yield current
