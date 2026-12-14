"""Find out how NoteWise was installed, whether it is stale, and upgrade it.

Only ``update`` and ``doctor`` call this; the server never goes online for it.

Keep this module and everything ``notewise update`` imports free of compiled
extensions: Windows cannot replace a loaded file, and uv leaves a broken install
behind when it tries.
"""

import json
import logging
import os
import subprocess
import sys
import tomllib
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from importlib.metadata import PackageNotFoundError, distribution, version
from pathlib import Path

from packaging.version import InvalidVersion, Version

from notewise.domain.errors import AppError, ErrorCode
from notewise.infrastructure.client_setup.planner import is_throwaway


_log = logging.getLogger(__name__)

PYPI = "https://pypi.org/pypi"
PACKAGES = ("notewise", "yt-dlp")
_TIMEOUT_SECONDS = 5
_UPGRADE_TIMEOUT_SECONDS = 600
_REFRESH_TIMEOUT_SECONDS = 120
# This process runs through these, so they are expected to be in use.
_OWN_FILES = {"python.exe", "pythonw.exe", "notewise.exe"}
_LOADABLE = {".pyd", ".dll", ".exe"}

Latest = Callable[[str], str | None]


class Method(StrEnum):
    """How this copy of NoteWise was installed."""

    UV_TOOL = "uv-tool"
    PIPX = "pipx"
    UVX = "uvx"
    PIP = "pip"
    SOURCE = "source"


@dataclass(frozen=True, slots=True)
class Install:
    """The installation and the command that upgrades it."""

    method: Method
    command: tuple[str, ...]
    # False when only the user can safely run the command.
    runnable: bool


@dataclass(frozen=True, slots=True)
class Release:
    """One package's installed and newest versions."""

    name: str
    current: str
    latest: str | None

    @property
    def outdated(self) -> bool:
        return self.latest is not None and Version(self.latest) > Version(self.current)


def latest_version(name: str, *, base_url: str | None = None) -> str | None:
    """Return the newest release on the index, or None when it cannot be asked.

    Pre-releases count only for someone already running one.
    """
    base = base_url or os.environ.get("NOTEWISE_PYPI_URL") or PYPI
    request = urllib.request.Request(  # noqa: S310 - https index, or the user's mirror
        f"{base.rstrip('/')}/{name}/json", headers={"User-Agent": "notewise"}
    )
    try:
        with urllib.request.urlopen(request, timeout=_TIMEOUT_SECONDS) as response:  # noqa: S310
            releases = json.load(response)["releases"]
        current = _installed(name)
        allow_pre = current is not None and Version(current).is_prerelease
        candidates = [
            Version(found)
            for found, files in releases.items()
            if any(not file.get("yanked") for file in files)
        ]
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        _log.info("Could not check %s: %s", name, error)
        return None
    usable = [found for found in candidates if allow_pre or not found.is_prerelease]
    return str(max(usable)) if usable else None


def releases(latest: Latest = latest_version) -> tuple[Release, ...]:
    """Return NoteWise and yt-dlp as installed and as published."""
    return tuple(
        Release(name, _installed(name) or "0", latest(name)) for name in PACKAGES
    )


def _installed(name: str) -> str | None:
    try:
        found = version(name)
        Version(found)
    except (PackageNotFoundError, InvalidVersion):
        return None
    return found


def detect_install(
    prefix: Path | None = None,
    which: Callable[[str], str | None] | None = None,
    *,
    source: bool | None = None,
) -> Install:
    """Work out who manages this installation."""
    import shutil  # noqa: PLC0415 - keeps the default out of the signature

    prefix = prefix or Path(sys.prefix)
    which = which or shutil.which
    if _from_source() if source is None else source:
        return Install(Method.SOURCE, ("git", "pull", "&&", "uv", "sync"), False)
    receipt = prefix / "uv-receipt.toml"
    if receipt.is_file():
        uv = which("uv")
        return _uv_install(receipt, uv)
    if (prefix / "pipx_metadata.json").is_file():
        pipx = which("pipx")
        upgrade = ("runpip", "notewise", "install", "--upgrade")
        command = (pipx or "pipx", *upgrade, "notewise", "yt-dlp[default]")
        return Install(Method.PIPX, command, bool(pipx))
    if is_throwaway(prefix):
        command = ("uvx", "--refresh", "--from", "notewise@latest", "notewise", "setup")
        return Install(Method.UVX, command, False)
    pip = (sys.executable, "-m", "pip", "install", "--upgrade")
    return Install(Method.PIP, (*pip, "notewise", "yt-dlp[default]"), False)


def _uv_install(receipt: Path, uv: str | None) -> Install:
    """Upgrade in place. A version pin has to be lifted by hand on Windows.

    Lifting it makes uv rebuild the environment, which Windows refuses while
    this program runs from it, leaving nothing installed.
    """
    program = uv or "uv"
    if not _is_pinned(receipt):
        command = (program, "tool", "upgrade", "--compile-bytecode", "notewise")
        return Install(Method.UV_TOOL, command, bool(uv))
    # Not "notewise@latest": that skips pre-releases and would go back to 1.x.
    newer = f"notewise>={_installed('notewise') or '2'}"
    command = (program, "tool", "install", "--upgrade", "--compile-bytecode", newer)
    return Install(Method.UV_TOOL, command, bool(uv) and os.name != "nt")


def _is_pinned(receipt: Path) -> bool:
    """Return True when the install asked for more than a minimum version."""
    try:
        requirements = tomllib.loads(receipt.read_text(encoding="utf-8"))
        specifiers = [
            str(item["specifier"])
            for item in requirements["tool"]["requirements"]
            if item.get("name") == "notewise" and "specifier" in item
        ]
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return False
    return any(not found.startswith(">=") or "," in found for found in specifiers)


def printable(command: tuple[str, ...]) -> str:
    """Join a command so that pasting it into a shell does not redirect."""
    return " ".join(f'"{word}"' if set(word) & set("<> ") else word for word in command)


def _from_source() -> bool:
    """Return True for an editable or local-directory install."""
    try:
        text = distribution("notewise").read_text("direct_url.json")
        details = json.loads(text) if text else {}
    except (PackageNotFoundError, ValueError):
        return False
    return "dir_info" in details


def files_in_use(prefix: Path | None = None, *, windows: bool | None = None) -> int:
    """Count files of this installation that another process has loaded.

    Only Windows locks them, so elsewhere this is always 0.
    """
    if not (os.name == "nt" if windows is None else windows):
        return 0
    prefix = prefix or Path(sys.prefix)
    found = 0
    for folder in (prefix / "Lib", prefix / "Scripts"):
        for path in folder.rglob("*"):
            if path.suffix.lower() not in _LOADABLE or path.name in _OWN_FILES:
                continue
            try:
                # A loaded image cannot be opened for writing.
                with path.open("r+b"):
                    pass
            except PermissionError:
                found += 1
            except OSError:
                continue
    return found


def upgrade(install: Install, target: Release) -> str:
    """Run the upgrade and return a note for the user.

    Raises:
        AppError: ``STATE`` when files are in use, ``UPSTREAM`` when it failed.
    """
    in_use = files_in_use()
    if in_use:
        raise AppError(
            ErrorCode.STATE,
            f"NoteWise is running elsewhere ({in_use} files in use); nothing was changed.",
            hint="Close your coding agents, or stop their notewise server, then retry.",
            retryable=True,
        )
    failure = _run(install.command, _UPGRADE_TIMEOUT_SECONDS)
    if not failure:
        return ""
    # Windows cannot overwrite the launcher that started this command, so uv
    # reports failure after the packages were upgraded. Ask the new install.
    wanted = target.latest if target.outdated else None
    if wanted and _working_version() == Version(wanted):
        return "Upgraded. The launcher was in use and was left as it is."
    raise AppError(
        ErrorCode.UPSTREAM,
        f"The upgrade failed: {failure}",
        hint=f"Run it yourself: {printable(install.command)}",
        retryable=True,
    )


def refresh_setup() -> str:
    """Let the upgraded program update the skills and registrations it installed."""
    command = (sys.executable, "-m", "notewise", "setup", "--refresh", "--yes")
    failure = _run(command, _REFRESH_TIMEOUT_SECONDS)
    return f"Run notewise setup: {failure}" if failure else ""


def _working_version() -> Version | None:
    """Return the version a fresh interpreter can actually import and start."""
    program = "import notewise.cli.app, notewise.container;print(notewise.__version__)"
    try:
        result = subprocess.run(  # noqa: S603 - our interpreter, fixed code
            (sys.executable, "-I", "-c", program),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            encoding="utf-8",
            timeout=_REFRESH_TIMEOUT_SECONDS,
            check=True,
        )
        return Version(result.stdout.strip())
    except (OSError, subprocess.SubprocessError, ValueError):
        return None


def _run(command: tuple[str, ...], timeout: int) -> str:
    """Run ``command`` and return "" on success, else why it failed."""
    try:
        result = subprocess.run(  # noqa: S603 - argument list built above
            command,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as error:
        return str(error)
    if not result.returncode:
        return ""
    return (result.stderr or result.stdout).strip()[-600:] or "no output"
