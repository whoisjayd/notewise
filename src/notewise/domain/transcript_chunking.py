"""Split a transcript into parts that each fit in one tool result."""

from collections.abc import Iterator, Sequence

from notewise.domain.models import Chapter, Part, Segment


# Below the 20 KiB at which Copilot CLI truncates, leaving room for metadata.
MAX_PART_BYTES = 14_000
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


def _split(
    segments: Sequence[Segment], max_bytes: int, *, timed: bool
) -> Iterator[tuple[list[str], float, float]]:
    lines: list[str] = []
    size = 0
    start = end = 0.0
    for segment in segments:
        prefix = f"[{format_timestamp(segment.start)}] " if timed else ""
        for text in _fit(segment.text, max_bytes - len(prefix) - 1):
            line = f"{prefix}{text}"
            line_size = len(line.encode()) + 1
            if lines and size + line_size > max_bytes:
                yield lines, start, end
                lines, size = [], 0
            if not lines:
                start = segment.start
            lines.append(line)
            size += line_size
            end = segment.start + segment.duration
    if lines:
        yield lines, start, end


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
