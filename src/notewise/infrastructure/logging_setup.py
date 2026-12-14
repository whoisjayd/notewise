"""stdlib logging to stderr and a rotating file, with credentials removed.

stdout carries the MCP protocol, so no handler may use it.
"""

import logging
import re
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path


_FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"
_MAX_LOG_BYTES = 1_000_000
_BACKUPS = 3
_REDACTED = "[REDACTED]"
_REDACTIONS = (
    # user:password@ in a URL, or in a proxy written without a scheme.
    (re.compile(r"(?<=://)[^/\s'\"]+@"), f"{_REDACTED}@"),
    (
        re.compile(r"(?<![\w/])[^\s/@:'\"=]+:[^\s/@'\"]+@(?=[\w.\[\]-]+:\d)"),
        f"{_REDACTED}@",
    ),
    # Whole header values.
    (
        re.compile(
            r"(?i)\b((?:set-)?cookie|(?:proxy-)?authorization)(['\"]?\s*[:=]\s*)[^\r\n]+"
        ),
        rf"\1\2{_REDACTED}",
    ),
    # Session cookies quoted outside a header.
    (
        re.compile(
            r"\b(__(?:Secure|Host)-\w+|[SH]?SID|S?APISID|LOGIN_INFO)=[^;\s'\"]+"
        ),
        rf"\1={_REDACTED}",
    ),
)


def redact(text: str) -> str:
    """Remove cookie and proxy credentials from ``text``."""
    for pattern, replacement in _REDACTIONS:
        text = pattern.sub(replacement, text)
    return text


class _RedactingFormatter(logging.Formatter):
    """Redacts the finished record, so tracebacks are covered too."""

    def format(self, record: logging.LogRecord) -> str:
        return redact(super().format(record))


class _StderrHandler(logging.StreamHandler):
    """Marks the handlers this module owns."""


class _FileHandler(RotatingFileHandler):
    """Marks the handlers this module owns."""


def configure_logging(home: Path, *, verbose: bool = False) -> None:
    """Install the handlers, replacing any from an earlier call.

    Args:
        home: NoteWise home; the log goes to ``home/logs``.
        verbose: Log debug detail, and show it on stderr.
    """
    root = logging.getLogger()
    for handler in list(root.handlers):
        if isinstance(handler, _StderrHandler | _FileHandler):
            root.removeHandler(handler)
            handler.close()
    root.setLevel(logging.DEBUG if verbose else logging.INFO)
    console = _StderrHandler(sys.stderr)
    console.setLevel(logging.DEBUG if verbose else logging.WARNING)
    _install(root, console)
    try:
        _install(root, _file_handler(home / "logs"))
    except OSError as error:
        logging.getLogger(__name__).warning("No log file: %s", error)


def _file_handler(directory: Path) -> logging.Handler:
    directory.mkdir(parents=True, exist_ok=True)
    return _FileHandler(
        directory / "notewise.log",
        maxBytes=_MAX_LOG_BYTES,
        backupCount=_BACKUPS,
        encoding="utf-8",
        errors="backslashreplace",
    )


def _install(logger: logging.Logger, handler: logging.Handler) -> None:
    handler.setFormatter(_RedactingFormatter(_FORMAT))
    logger.addHandler(handler)
