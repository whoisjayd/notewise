"""Copy the skill shipped in the package into a client's skills folder."""

import contextlib
import json
from importlib.resources import files
from importlib.resources.abc import Traversable
from pathlib import Path

from notewise.infrastructure.client_setup.config_files import Edit, Status


SKILL_NAME = "video-notes"
# Lists the files this program wrote, so it never replaces a user's own skill.
MARKER = ".notewise-skill.json"
_NOT_OURS = "A skill with this name that NoteWise did not write is already there."
_LINK = "It is a link, so something else manages it."


def bundled_skill() -> dict[str, bytes]:
    """Return the skill's files by relative path."""
    root = files("notewise").joinpath("bundled_skill", SKILL_NAME)
    return dict(_walk(root, ""))


def _walk(folder: Traversable, prefix: str) -> list[tuple[str, bytes]]:
    found: list[tuple[str, bytes]] = []
    for item in folder.iterdir():
        name = f"{prefix}{item.name}"
        if item.is_dir():
            found += _walk(item, f"{name}/")
        else:
            found.append((name, item.read_bytes()))
    return found


def inspect_skill(target: Path, skill: dict[str, bytes]) -> Edit:
    """Say what installing into ``target`` would do."""
    if target.is_symlink():
        return Edit(Status.KEPT, detail=_LINK)
    if not target.exists():
        return Edit(Status.ADD)
    if all(_read(target / name) == data for name, data in skill.items()):
        return Edit(Status.UNCHANGED)
    if (target / MARKER).is_file():
        return Edit(Status.UPDATE)
    return Edit(Status.KEPT, detail=_NOT_OURS)


def inspect_removal(target: Path) -> Edit:
    """Say what removing the skill from ``target`` would do."""
    if target.is_symlink():
        return Edit(Status.KEPT, detail=_LINK)
    if not target.exists():
        return Edit(Status.UNCHANGED, detail="Not installed.")
    if (target / MARKER).is_file():
        return Edit(Status.REMOVE)
    return Edit(Status.KEPT, detail=_NOT_OURS)


def install_skill(target: Path, skill: dict[str, bytes]) -> None:
    """Write the skill, removing files an earlier version left behind."""
    for name in _written(target) - set(skill):
        (target / name).unlink(missing_ok=True)
    for name, data in skill.items():
        path = target / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    (target / MARKER).write_text(json.dumps(sorted(skill)), encoding="utf-8")


def remove_skill(target: Path) -> None:
    """Delete the files NoteWise wrote, and folders that leaves empty."""
    for name in _written(target):
        (target / name).unlink(missing_ok=True)
    (target / MARKER).unlink(missing_ok=True)
    folders = sorted((p for p in target.rglob("*") if p.is_dir()), reverse=True)
    for folder in (*folders, target):
        # A folder holding the user's own files stays.
        with contextlib.suppress(OSError):
            folder.rmdir()


def _written(target: Path) -> set[str]:
    try:
        names = json.loads((target / MARKER).read_bytes())
    except (OSError, ValueError):
        return set()
    if not isinstance(names, list):
        return set()
    # The marker is a file on disk: never delete outside the skill because of it.
    root = target.resolve()
    return {
        name
        for name in names
        if isinstance(name, str) and (target / name).resolve().is_relative_to(root)
    }


def _read(path: Path) -> bytes | None:
    try:
        return path.read_bytes()
    except OSError:
        return None
