"""Read a transcript file the user pointed at, and nothing else."""

import stat
from pathlib import Path

from notewise.domain.errors import AppError, ErrorCode


MAX_TRANSCRIPT_BYTES = 5 * 1024 * 1024
_SUFFIXES = (".srt", ".vtt", ".txt")


class LocalTranscriptReader:
    """Reads size-capped ``.srt``, ``.vtt`` and ``.txt`` files."""

    def read(self, path: str) -> str:
        """Return the file's text with Unix newlines.

        Raises:
            AppError: ``NOT_FOUND`` for a missing file, ``INVALID_INPUT`` for a
                wrong type, a link, an oversized file or text that is not UTF-8.
        """
        try:
            source = Path(path).expanduser()
        except RuntimeError as error:
            # "~name" for a user with no home folder.
            raise _invalid(f"Cannot resolve the path: {path}") from error
        if source.suffix.lower() not in _SUFFIXES:
            raise _invalid(f"Only {', '.join(_SUFFIXES)} files can be imported.")
        try:
            # lstat: a link named .txt must not expose whatever it points at,
            # and opening a pipe or device could block.
            if not stat.S_ISREG(source.lstat().st_mode):
                raise _invalid(f"Not a regular file: {path}")
            with source.open("rb") as handle:
                data = handle.read(MAX_TRANSCRIPT_BYTES + 1)
        except FileNotFoundError as error:
            raise AppError(ErrorCode.NOT_FOUND, f"No such file: {path}") from error
        except (OSError, ValueError) as error:
            raise _invalid(f"Cannot read the file: {error}") from error
        if len(data) > MAX_TRANSCRIPT_BYTES:
            raise _invalid("The file is larger than 5 MB.")
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError as error:
            raise _invalid("The file is not UTF-8 text.") from error
        return text.replace("\r\n", "\n")


def _invalid(message: str) -> AppError:
    return AppError(
        ErrorCode.INVALID_INPUT,
        message,
        hint="Pass a UTF-8 .srt, .vtt or .txt file, or paste the text.",
    )
