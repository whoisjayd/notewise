"""Notes on disk, in the layout 1.x used.

Each video owns one name under the root: a folder of sections holding a manifest,
with the combined documents beside it.
"""

import json
import re
import secrets
import shutil
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

from notewise.domain.errors import AppError, ErrorCode
from notewise.domain.filenames import sanitize_filename, truncate_utf16, utf16_length
from notewise.domain.models import NoteKind, Part, VideoInfo
from notewise.infrastructure.atomic_files import (
    atomic_write,
    resolve_inside,
    retry_locked,
)


MANIFEST_NAME = ".notewise-output.json"
_SCHEMA_VERSION = 2
_MAX_PATH = 259
# Linux and macOS cap a name at 255 bytes; leave room for what gets appended.
_MAX_NAME_BYTES = 220
# The longest thing appended to a video's name: "/.notewise-output.json".
_STEM_RESERVE = 24
_PART_SUFFIX = ".md.bak"
_PART_FILE = re.compile(r"(\d{2,})_.*\.md")
_QUIZ_SUFFIX = "_quiz"


class FileNoteStore:
    """Writes notes under one output root and nowhere else."""

    def __init__(self, root: Path) -> None:
        self._root = root.resolve()

    def save_part(
        self, video: VideoInfo, part: Part, markdown: str, *, overwrite: bool = False
    ) -> Path:
        with _storage_errors():
            stem = self._claim(video)
            folder = resolve_inside(self._root, stem)
            existing = _part_files(folder).get(part.index)
            name = existing.name if existing else _part_name(folder, part)
            path = resolve_inside(self._root, stem, name)
            _save(path, markdown, overwrite=overwrite)
            _write_manifest(folder, video.video_id)
        return path

    def read_parts(self, video: VideoInfo) -> dict[int, str]:
        with _storage_errors():
            stem = self._locate(video)
            if stem is None:
                return {}
            files = _part_files(resolve_inside(self._root, stem))
            return {
                index: _read_text(resolve_inside(self._root, stem, path.name))
                for index, path in sorted(files.items())
            }

    def save_document(
        self,
        video: VideoInfo,
        kind: NoteKind,
        markdown: str,
        *,
        overwrite: bool = False,
    ) -> Path:
        with _storage_errors():
            name = f"{_document_stem(self._claim(video), kind)}.md"
            path = resolve_inside(self._root, name)
            _save(path, markdown, overwrite=overwrite)
        return path

    def read_document(self, video: VideoInfo, kind: NoteKind) -> str | None:
        with _storage_errors():
            stem = self._locate(video)
            if stem is None:
                return None
            name = f"{_document_stem(stem, kind)}.md"
            path = resolve_inside(self._root, name)
            return _read_text(path) if path.is_file() else None

    def export_stem(self, video: VideoInfo, kind: NoteKind) -> Path:
        """Return the export path without its extension, inside the root.

        Titles may contain dots, so append the extension; do not use
        ``Path.with_suffix``.
        """
        with _storage_errors():
            stem = self._claim(video)
            return resolve_inside(self._root, _document_stem(stem, kind))

    def _names(self, video: VideoInfo) -> tuple[str, str]:
        """Return the plain name and the one carrying the video id."""
        budget = _MAX_PATH - utf16_length(str(self._root)) - 1 - _STEM_RESERVE
        suffix = f" ({sanitize_filename(video.video_id)})"
        if budget <= utf16_length(suffix):
            raise AppError(
                ErrorCode.PATH_UNSAFE,
                f"The output folder path is too long: {self._root}",
                hint="Set NOTEWISE_OUTPUT_DIR to a shorter path.",
            )
        plain = _fit_name(video.title, budget)
        tagged = _fit_name(video.title, budget - utf16_length(suffix))
        return plain, f"{tagged}{suffix}"

    def _locate(self, video: VideoInfo) -> str | None:
        """Return the name this video already owns, without creating anything."""
        plain, tagged = self._names(video)
        if self._owner(plain) == video.video_id:
            return plain
        if self._owner(tagged) == video.video_id:
            return tagged
        # A name carrying the id is this video's even without a manifest (1.x).
        unclaimed = not resolve_inside(self._root, tagged, MANIFEST_NAME).exists()
        return tagged if unclaimed and self._is_used(tagged) else None

    def _claim(self, video: VideoInfo) -> str:
        """Return this video's name, taking ownership of it first if needed."""
        plain, tagged = self._names(video)
        self._root.mkdir(parents=True, exist_ok=True)
        owned = self._locate(video)
        if owned is None:
            if self._is_free(plain):
                self._create_folder(plain, video.video_id)
            # Checked again: a concurrent save of this video may have won.
            owned = plain if self._owner(plain) == video.video_id else tagged
        self._adopt(owned, video.video_id)
        return owned

    def _is_used(self, stem: str) -> bool:
        names = (stem, f"{stem}.md", f"{stem}{_QUIZ_SUFFIX}.md")
        return any(resolve_inside(self._root, name).exists() for name in names)

    def _is_free(self, stem: str) -> bool:
        if self._is_used(stem):
            return False
        # "X" writes "X_quiz.md", so "X" and "X_quiz" cannot belong to two videos.
        neighbours = [f"{stem}{_QUIZ_SUFFIX}"]
        if stem.endswith(_QUIZ_SUFFIX) and stem != _QUIZ_SUFFIX:
            neighbours.append(stem.removesuffix(_QUIZ_SUFFIX))
        return not any(resolve_inside(self._root, name).exists() for name in neighbours)

    def _owner(self, stem: str) -> str | None:
        manifest = resolve_inside(self._root, stem, MANIFEST_NAME)
        try:
            data = json.loads(_read_bytes(manifest))
        except (FileNotFoundError, NotADirectoryError, ValueError):
            return None
        owner = data.get("video_id") if isinstance(data, dict) else None
        return owner if isinstance(owner, str) else None

    def _create_folder(self, stem: str, video_id: str) -> None:
        """Publish a folder that already holds its manifest, if the name is free."""
        temporary = self._root / f".nw-{secrets.token_hex(4)}"
        temporary.mkdir()
        try:
            _write_manifest(temporary, video_id)
            target = resolve_inside(self._root, stem)
            retry_locked(lambda: temporary.rename(target))
        except OSError:
            # Lost the race: the caller reads who owns the name now.
            if not resolve_inside(self._root, stem).exists():
                raise
        finally:
            shutil.rmtree(temporary, ignore_errors=True)

    def _adopt(self, stem: str, video_id: str) -> None:
        """Ensure the folder exists and its manifest names this video."""
        folder = resolve_inside(self._root, stem)
        if not folder.exists():
            self._create_folder(stem, video_id)
        manifest = resolve_inside(self._root, stem, MANIFEST_NAME)
        if folder.is_dir() and not manifest.exists():
            _write_manifest(folder, video_id)
        if self._owner(stem) != video_id:
            raise AppError(
                ErrorCode.OUTPUT_EXISTS,
                f"Another item already uses the name: {folder}",
                hint="Move or rename it, then save again.",
            )


@contextmanager
def _storage_errors() -> Generator[None]:
    try:
        yield
    except OSError as error:
        raise AppError(
            ErrorCode.STATE,
            f"Cannot access the notes folder: {error}",
            hint="Check permissions and free space in the output folder.",
        ) from error


def _fit_name(title: str, units: int) -> str:
    """Return a safe name within both the UTF-16 and the byte limit."""
    name = sanitize_filename(title.encode(errors="ignore").decode())
    name = truncate_utf16(name, units)
    name = name.encode()[:_MAX_NAME_BYTES].decode(errors="ignore")
    # Cutting can expose a trailing dot or a device name.
    return sanitize_filename(name)


def _document_stem(stem: str, kind: NoteKind) -> str:
    return f"{stem}{_QUIZ_SUFFIX}" if kind is NoteKind.QUIZ else stem


def _part_name(folder: Path, part: Part) -> str:
    prefix = f"{part.index:02d}_"
    used = utf16_length(str(folder)) + 1 + len(prefix) + len(_PART_SUFFIX)
    title = _fit_name(part.title, max(_MAX_PATH - used, 1))
    return f"{prefix}{title}.md"


def _part_files(folder: Path) -> dict[int, Path]:
    if not folder.is_dir():
        return {}
    files: dict[int, Path] = {}
    for path in sorted(folder.iterdir()):
        match = _PART_FILE.fullmatch(path.name)
        # 1.x kept the quiz inside the folder, named after it.
        if match and path.name != f"{folder.name}{_QUIZ_SUFFIX}.md":
            files.setdefault(int(match[1]), path)
    return files


def _write_manifest(folder: Path, video_id: str) -> None:
    manifest = {
        "video_id": video_id,
        "chapter_files": [path.name for _, path in sorted(_part_files(folder).items())],
        "schema_version": _SCHEMA_VERSION,
    }
    data = json.dumps(manifest, sort_keys=True).encode()
    atomic_write(folder / MANIFEST_NAME, data, overwrite=True)


def _unix_newlines(data: bytes) -> bytes:
    return data.replace(b"\r\n", b"\n")


def _read_text(path: Path) -> str:
    return _unix_newlines(_read_bytes(path)).decode(errors="replace")


def _read_bytes(path: Path) -> bytes:
    """Read a file that another save may be replacing at this moment."""
    content: list[bytes] = []
    retry_locked(lambda: content.append(path.read_bytes()))
    return content[0]


def _save(path: Path, markdown: str, *, overwrite: bool) -> None:
    """Write one note: no-op when unchanged, one ``.bak`` when replaced."""
    try:
        data = _unix_newlines(markdown.encode())
    except UnicodeEncodeError as error:
        raise AppError(
            ErrorCode.INVALID_INPUT, "The note is not valid Unicode text."
        ) from error
    previous = path.read_bytes() if path.is_file() else None
    if previous is not None:
        if _unix_newlines(previous) == data:
            return
        if overwrite:
            backup = path.with_name(f"{path.name}.bak")
            atomic_write(backup, previous, overwrite=True)
    try:
        atomic_write(path, data, overwrite=overwrite)
    except AppError:
        # An identical concurrent save is still a no-op.
        if not path.is_file() or _unix_newlines(path.read_bytes()) != data:
            raise
