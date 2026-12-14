"""Put an ``AppError`` into the one string a tool error carries."""

import functools
from collections.abc import Callable
from typing import ParamSpec, TypeVar

from mcp.server.mcpserver.exceptions import ToolError

from notewise.domain.errors import AppError


P = ParamSpec("P")
R = TypeVar("R")


def describe(error: AppError) -> str:
    """Return ``code: message Hint: ... retryable: ...``."""
    hint = f" Hint: {error.hint}" if error.hint else ""
    retryable = "true" if error.retryable else "false"
    return f"{error.code}: {error.message}{hint} retryable: {retryable}"


def reports_app_errors(function: Callable[P, R]) -> Callable[P, R]:
    """Raise ``ToolError`` for expected failures, keeping the signature."""

    @functools.wraps(function)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
        try:
            return function(*args, **kwargs)
        except AppError as error:
            raise ToolError(describe(error)) from error

    return wrapper
