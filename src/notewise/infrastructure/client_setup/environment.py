"""Where this user keeps things. Injected so tests never touch the real home."""

import os
import shutil
import sys
import sysconfig
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True, slots=True)
class Environment:
    """The parts of the machine that client detection and setup read."""

    home: Path
    variables: Mapping[str, str] = field(default_factory=dict)
    which: Callable[[str], str | None] = shutil.which
    windows: bool = os.name == "nt"
    mac: bool = sys.platform == "darwin"
    # The ``notewise`` script of the installation that is running, if it has one.
    own: str | None = None

    def directory(self, variable: str, *default: str) -> Path:
        """Return the path ``variable`` names, else ``home/default``."""
        value = self.variables.get(variable)
        return Path(value).expanduser() if value else self.home.joinpath(*default)


def current_environment() -> Environment:
    """Return the environment of this process."""
    return Environment(home=Path.home(), variables=dict(os.environ), own=_own_script())


def _own_script() -> str | None:
    """Return this installation's script; an older one may be first on PATH."""
    name = "notewise.exe" if os.name == "nt" else "notewise"
    script = Path(sysconfig.get_path("scripts")) / name
    return str(script) if script.is_file() else None
