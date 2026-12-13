"""The single error type that crosses layer boundaries."""

from enum import StrEnum


class ErrorCode(StrEnum):
    """Stable, public error identifiers."""

    INVALID_INPUT = "invalid_input"
    NOT_FOUND = "not_found"
    NO_CAPTIONS = "no_captions"
    BLOCKED = "blocked"
    TOKEN_REQUIRED = "token_required"  # noqa: S105 - an error code
    UNAVAILABLE = "unavailable"
    OUTPUT_EXISTS = "output_exists"
    PATH_UNSAFE = "path_unsafe"
    EXPORT_FAILED = "export_failed"
    UPSTREAM = "upstream"
    STATE = "state"


class AppError(Exception):
    """An expected failure with a next step the user or agent can act on."""

    def __init__(
        self,
        code: ErrorCode,
        message: str,
        *,
        hint: str = "",
        retryable: bool = False,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.hint = hint
        self.retryable = retryable
