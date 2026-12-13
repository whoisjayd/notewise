"""Settings read from the environment. Nothing here writes to it."""

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class Settings:
    """Everything a user can configure."""

    home: Path
    output_dir: Path
    cookie_file: Path | None = None
    proxy: str | None = None
    language: str | None = None


def load_settings(
    env: Mapping[str, str] | None = None, project_dir: Path | None = None
) -> Settings:
    """Build settings from ``env`` (default: the process environment).

    Args:
        env: Variables to read. Empty values count as unset.
        project_dir: The client's project folder, preferred over
            ``CLAUDE_PROJECT_DIR``.
    """
    values = os.environ if env is None else env
    home = _path(values.get("NOTEWISE_HOME")) or Path.home() / ".notewise"
    cookie_file = _path(values.get("NOTEWISE_COOKIE_FILE"))
    return Settings(
        home=home,
        output_dir=_output_dir(values, project_dir),
        cookie_file=cookie_file,
        proxy=values.get("NOTEWISE_PROXY") or None,
        language=values.get("NOTEWISE_LANGUAGE") or None,
    )


def _output_dir(values: Mapping[str, str], project_dir: Path | None) -> Path:
    explicit = _path(values.get("NOTEWISE_OUTPUT_DIR"))
    if explicit:
        return explicit
    project = project_dir or _path(values.get("CLAUDE_PROJECT_DIR"))
    return project / "notes" if project else Path.home() / "NoteWise"


def _path(value: str | None) -> Path | None:
    return Path(value).expanduser().absolute() if value else None
