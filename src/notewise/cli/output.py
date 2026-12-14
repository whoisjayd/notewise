"""The only module that writes to stdout."""

import io
import json
import sys
from dataclasses import asdict
from typing import TYPE_CHECKING, Any

from notewise.domain.errors import AppError, ErrorCode


if TYPE_CHECKING:
    from _typeshed import DataclassInstance


SCHEMA_VERSION = 1
# Part of the public interface: never renumber.
EXIT_CODES = {
    ErrorCode.INVALID_INPUT: 2,
    ErrorCode.NOT_FOUND: 3,
    ErrorCode.NO_CAPTIONS: 4,
    ErrorCode.BLOCKED: 5,
    ErrorCode.TOKEN_REQUIRED: 6,
    ErrorCode.UNAVAILABLE: 7,
    ErrorCode.OUTPUT_EXISTS: 8,
    ErrorCode.PATH_UNSAFE: 9,
    ErrorCode.EXPORT_FAILED: 10,
    ErrorCode.UPSTREAM: 11,
    ErrorCode.STATE: 12,
}


def emit(result: "DataclassInstance | dict[str, Any]", *, as_json: bool) -> None:
    """Print a result."""
    data = result if isinstance(result, dict) else asdict(result)
    if as_json:
        _write_json({"schema_version": SCHEMA_VERSION, **data})
        return
    for key, value in data.items():
        _write(f"{key}: {_plain(value)}")


def emit_text(line: str) -> None:
    """Print one line of human output."""
    _write(line)


def emit_error(error: AppError, *, as_json: bool) -> int:
    """Print a failure and return its exit code."""
    if as_json:
        details = {
            "code": error.code,
            "message": error.message,
            "hint": error.hint,
            "retryable": error.retryable,
        }
        _write_json({"schema_version": SCHEMA_VERSION, "error": details})
    else:
        sys.stderr.write(f"Error ({error.code}): {error.message}\n")
        if error.hint:
            sys.stderr.write(f"{error.hint}\n")
    return EXIT_CODES[error.code]


def _plain(value: object) -> str:
    if isinstance(value, str):
        return value
    return json.dumps(value, ensure_ascii=False, default=str)


def _write_json(data: dict[str, Any]) -> None:
    _write(json.dumps(data, ensure_ascii=False, default=str))


def _write(line: str) -> None:
    # Titles are not limited to the console's code page.
    stream = sys.stdout  # noqa: TID251
    if isinstance(stream, io.TextIOWrapper):
        stream.reconfigure(encoding="utf-8")
    stream.write(f"{line}\n")
