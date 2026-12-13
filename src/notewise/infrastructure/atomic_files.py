"""Atomic writes and path containment for everything NoteWise puts on disk."""

import os
import re
import secrets
import stat
import time
from collections.abc import Callable
from pathlib import Path

from notewise.domain.errors import AppError, ErrorCode


_UNSAFE_NAME = re.compile(r'[<>:"/\\|?*\x00-\x1f]|[ .]$|^$')
_DEVICE_NAME = re.compile(r"(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(\.|$)", re.IGNORECASE)
_JUNCTION_TAG = 0xA0000003
_LOCK_RETRIES = 6
_LOCK_DELAY_SECONDS = 0.02
# Windows rename refuses an existing target; POSIX rename silently replaces it.
_RENAME_IS_EXCLUSIVE = os.name == "nt"


def atomic_write(path: Path, data: bytes, *, overwrite: bool) -> None:
    """Write ``data`` to ``path`` so readers see the old file or the new one.

    Args:
        path: Destination file. Its parent directory must exist.
        data: Complete file content.
        overwrite: Replace an existing file instead of refusing.

    Raises:
        AppError: ``OUTPUT_EXISTS`` if ``path`` exists and ``overwrite`` is false.
        OSError: The file system rejected the write.
    """
    temporary = path.with_name(f".nw-{secrets.token_hex(4)}.tmp")
    try:
        _write_new(temporary, data)
        if overwrite:
            retry_locked(lambda: temporary.replace(path))
        else:
            _publish_new(temporary, path, data)
    finally:
        temporary.unlink(missing_ok=True)


def retry_locked(operation: Callable[[], object]) -> None:
    """Run a rename, waiting out the short locks Windows scanners and readers hold."""
    for attempt in range(1, _LOCK_RETRIES):
        try:
            operation()
        except PermissionError:
            time.sleep(_LOCK_DELAY_SECONDS * attempt)
        else:
            return
    operation()


def resolve_inside(root: Path, *parts: str) -> Path:
    """Join single path components onto ``root`` without ever leaving it.

    ``root`` itself may be a link the user chose; nothing below it may be.

    Args:
        root: Directory that must contain the result.
        *parts: File or directory names, one component each.

    Returns:
        The resolved path, which need not exist.

    Raises:
        AppError: ``PATH_UNSAFE`` for a separator, ``..``, a device name, a
            symlink or a junction.
    """
    current = root.resolve()
    for part in parts:
        if _UNSAFE_NAME.search(part) or _DEVICE_NAME.match(part):
            raise _unsafe(part)
        current /= part
        if _is_link(current):
            raise _unsafe(part)
    return current


def _is_link(path: Path) -> bool:
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    except (OSError, ValueError) as error:
        raise _unsafe(path.name) from error
    return (
        stat.S_ISLNK(info.st_mode)
        or getattr(info, "st_reparse_tag", 0) == _JUNCTION_TAG
    )


def _write_new(path: Path, data: bytes) -> None:
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
    descriptor = os.open(path, flags, 0o666)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def _publish_new(temporary: Path, path: Path, data: bytes) -> None:
    """Give ``temporary`` the name ``path``, failing if that name is taken."""
    try:
        if _RENAME_IS_EXCLUSIVE:
            retry_locked(lambda: temporary.rename(path))
            return
        try:
            path.hardlink_to(temporary)
        except FileExistsError:
            raise
        except OSError:
            # The file system has no hard links: stay exclusive, lose atomicity.
            _write_new(path, data)
    except FileExistsError as error:
        raise AppError(
            ErrorCode.OUTPUT_EXISTS,
            f"File already exists: {path}",
            hint="Pass overwrite to replace it.",
        ) from error


def _unsafe(part: str) -> AppError:
    return AppError(
        ErrorCode.PATH_UNSAFE,
        f"Refusing an unsafe path component: {part[:100]!r}",
        hint="Remove links from the output folder or choose another one.",
    )
