"""Checks behind ``notewise doctor``. Reads only, and never prints a secret."""

import datetime
import os
import shutil
import sqlite3
import sys
import sysconfig
import tempfile
from dataclasses import dataclass
from enum import StrEnum
from importlib.metadata import PackageNotFoundError, version
from importlib.util import find_spec
from pathlib import Path

from notewise import __version__
from notewise.infrastructure import self_update
from notewise.infrastructure.client_setup.config_files import Status
from notewise.infrastructure.client_setup.environment import Environment
from notewise.infrastructure.client_setup.planner import plan_setup, select_clients
from notewise.infrastructure.exporters.pdf_renderer import find_browser
from notewise.infrastructure.settings import Settings


_STALE_DAYS = 60
# Releases carrying the fix for the WAL-reset corruption bug.
_WAL_FIXED = (3, 51, 3)
_WAL_BACKPORTS = {(3, 50): 7, (3, 44): 6}


class Level(StrEnum):
    """How much a finding matters."""

    OK = "ok"
    WARN = "warn"
    FAIL = "fail"


@dataclass(frozen=True, slots=True)
class Check:
    """One finding."""

    name: str
    level: Level
    detail: str


def run_checks(
    env: Environment, settings: Settings, *, online: bool = True
) -> tuple[Check, ...]:
    """Return every finding. Being offline is never a failure."""
    python = sys.version.split()[0]
    return (
        Check("notewise", Level.OK, f"{__version__} on Python {python}"),
        _yt_dlp(datetime.datetime.now(tz=datetime.UTC).date()),
        *(_updates() if online else ()),
        _javascript(env),
        _sqlite(sqlite3.sqlite_version_info),
        _browser(),
        _writable("home", settings.home),
        _writable("output folder", settings.output_dir),
        *_cookies(settings.cookie_file),
        *_clients(env),
    )


def _yt_dlp(today: datetime.date) -> Check:
    try:
        found = version("yt-dlp")
        year, month, day = (int(part) for part in found.split(".")[:3])
        released = datetime.date(year, month, day)
    except (PackageNotFoundError, ValueError):
        return Check("yt-dlp", Level.FAIL, "Not installed; reinstall notewise.")
    if (today - released).days > _STALE_DAYS:
        detail = f"{found} is over {_STALE_DAYS} days old; run: notewise update"
        return Check("yt-dlp", Level.WARN, detail)
    return Check("yt-dlp", Level.OK, found)


def _updates() -> list[Check]:
    checks = []
    for release in self_update.releases():
        name = f"latest {release.name}"
        if release.latest is None:
            checks.append(Check(name, Level.OK, "Could not check (offline?)."))
        elif release.outdated:
            detail = f"{release.latest} is available; run: notewise update"
            checks.append(Check(name, Level.WARN, detail))
        else:
            checks.append(Check(name, Level.OK, "Up to date."))
    return checks


def _javascript(env: Environment) -> Check:
    search = os.pathsep.join(
        [sysconfig.get_path("scripts"), env.variables.get("PATH", "")]
    )
    name = "JavaScript runtime"
    if env.which("deno") or _on_path("deno", search):
        return Check(name, Level.OK, "deno")
    if find_spec("nodejs_wheel"):
        return Check(name, Level.OK, "bundled node")
    return Check(name, Level.WARN, "No deno found; some videos may not load.")


def _on_path(program: str, search: str) -> bool:
    return shutil.which(program, path=search) is not None


def _sqlite(found: tuple[int, ...]) -> Check:
    text = ".".join(map(str, found))
    fixed = _WAL_BACKPORTS.get((found[0], found[1]))
    if found >= _WAL_FIXED or (fixed is not None and found[2] >= fixed):
        return Check("SQLite", Level.OK, text)
    detail = f"{text} has a rare WAL corruption bug; a newer Python fixes it."
    return Check("SQLite", Level.WARN, detail)


def _browser() -> Check:
    browser = find_browser()
    if browser:
        return Check("PDF export", Level.OK, browser)
    detail = "No Edge, Chrome or Chromium; PDF export saves HTML instead."
    return Check("PDF export", Level.WARN, detail)


def _writable(name: str, folder: Path) -> Check:
    existing = next((path for path in (folder, *folder.parents) if path.exists()), None)
    failed = Check(name, Level.FAIL, f"Cannot write to {folder}")
    if existing is None or not existing.is_dir():
        return failed
    try:
        with tempfile.TemporaryFile(dir=existing):
            pass
    except OSError:
        return failed
    return Check(name, Level.OK, str(folder))


def _cookies(path: Path | None) -> tuple[Check, ...]:
    if path is None:
        return ()
    if path.is_file():
        return (Check("cookie file", Level.OK, str(path)),)
    return (Check("cookie file", Level.FAIL, f"No such file: {path}"),)


def _clients(env: Environment) -> list[Check]:
    steps = plan_setup(env, select_clients(env))
    if not steps:
        return [Check("clients", Level.WARN, "No supported coding agent was found.")]
    levels = {Status.UNCHANGED: Level.OK, Status.FAILED: Level.FAIL}
    notes = {
        Status.UNCHANGED: "set up",
        Status.ADD: "not set up; run notewise setup",
        Status.UPDATE: "out of date; run notewise setup",
    }
    return [
        Check(
            f"{', '.join(step.change.clients)} {step.change.kind}",
            levels.get(step.change.status, Level.WARN),
            notes.get(step.change.status, f"{step.change.status}: see notewise setup"),
        )
        for step in steps
    ]
