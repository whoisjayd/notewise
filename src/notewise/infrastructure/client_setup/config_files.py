"""Edit one server entry in a config file's text, leaving the rest alone.

Only an entry that starts NoteWise is ever changed or removed. A file that cannot
be edited safely is left for the user with the text to paste.
"""

import json
import re
import tomllib
from dataclasses import dataclass
from enum import StrEnum
from pathlib import PurePath
from typing import Any

from notewise.infrastructure.client_setup import jsonc
from notewise.infrastructure.client_setup.clients import (
    SERVER_NAME,
    ConfigFormat,
    ServerConfig,
)


class Status(StrEnum):
    """What setup will do, or did, with one item."""

    ADD = "add"
    UPDATE = "update"
    REMOVE = "remove"
    ADDED = "added"
    UPDATED = "updated"
    REMOVED = "removed"
    UNCHANGED = "unchanged"
    KEPT = "kept"
    SKIPPED = "skipped"
    MANUAL = "manual"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class Edit:
    """The outcome for one file. ``content`` is set only when it must be written."""

    status: Status
    content: str | None = None
    detail: str = ""


_KEPT = "Another program is configured under the name 'notewise'; left as it is."
_EXTENSIONS = re.compile(r"extensions:[ \t]*(#.*)?")
# Where the clients put the command in an entry.
_COMMAND_KEYS = ("command", "args", "cmd")


def edit_config(config: ServerConfig, text: str) -> Edit:
    """Return the edit that makes ``text`` start the server as ``config`` says."""
    editors = {
        ConfigFormat.JSON: _register_json,
        ConfigFormat.TOML: _register_toml,
        ConfigFormat.GOOSE_YAML: _register_goose,
    }
    return editors[config.format](config, text)


def remove_from_config(config: ServerConfig, text: str) -> Edit:
    """Return the edit that takes NoteWise's entry out of ``text``."""
    if not text.strip():
        return _not_ours(None)
    editors = {
        ConfigFormat.JSON: _remove_json,
        ConfigFormat.TOML: _remove_toml,
        ConfigFormat.GOOSE_YAML: _remove_goose,
    }
    return editors[config.format](config, text)


def read_entry(config: ServerConfig, text: str) -> object:
    """Return the configured entry, or None. Unreadable files count as None."""
    try:
        if config.format is ConfigFormat.TOML:
            return _lookup(config, tomllib.loads(text))
        return _lookup(config, jsonc.parse(text))
    except ValueError:
        return None


def snippet(config: ServerConfig) -> str:
    """Return what to paste by hand."""
    if config.format is ConfigFormat.TOML:
        return _toml_block(config, config.entry)
    if config.format is ConfigFormat.GOOSE_YAML:
        return "\n".join(["extensions:", *_yaml_entry(config.entry, "  ")])
    document: dict[str, Any] = {SERVER_NAME: config.entry}
    for key in reversed(config.keys):
        document = {key: document}
    return json.dumps(document, indent=2)


def is_ours(entry: object) -> bool:
    """Return True when the entry starts NoteWise."""
    if not isinstance(entry, dict):
        return False
    words: list[object] = []
    for key in _COMMAND_KEYS:
        value = entry.get(key)
        words += value if isinstance(value, list) else [value]
    return any(
        isinstance(word, str)
        and (PurePath(word).stem == "notewise" or word.startswith("notewise=="))
        for word in words
    )


def compare(entry: object, wanted: dict[str, Any]) -> Status:
    """Judge an entry that is already there."""
    if isinstance(entry, dict) and all(
        entry.get(key) == wanted.get(key) for key in _COMMAND_KEYS
    ):
        return Status.UNCHANGED
    return Status.UPDATE if is_ours(entry) else Status.KEPT


def _lookup(config: ServerConfig, document: object) -> object:
    for key in (*config.keys, SERVER_NAME):
        if not isinstance(document, dict):
            return None
        document = document.get(key)
    return document


def _refreshed(old: object, wanted: dict[str, Any]) -> dict[str, Any]:
    """Replace the command, keeping whatever else the user added."""
    kept = old if isinstance(old, dict) else {}
    return kept | {key: wanted[key] for key in _COMMAND_KEYS if key in wanted}


def _existing(entry: object, wanted: dict[str, Any]) -> Edit | None:
    """Return the outcome when nothing has to be rewritten."""
    status = compare(entry, wanted)
    if status is Status.UPDATE:
        return None
    return Edit(status, detail=_KEPT if status is Status.KEPT else "")


def _manual(config: ServerConfig, reason: str) -> Edit:
    return Edit(Status.MANUAL, detail=f"{reason} Add this yourself:\n{snippet(config)}")


def _register_json(config: ServerConfig, text: str) -> Edit:
    try:
        document = jsonc.parse(text) if text.strip() else {}
        old = _lookup(config, document)
        entry, status = config.entry, Status.ADD
        if old is not None:
            if settled := _existing(old, config.entry):
                return settled
            entry, status = _refreshed(old, config.entry), Status.UPDATE
            text = jsonc.remove(text, config.keys, SERVER_NAME)
        content = jsonc.insert(text, config.keys, SERVER_NAME, entry)
        written = _lookup(config, jsonc.parse(content))
    except ValueError:
        return _manual(config, "The file is not JSON this can edit safely.")
    if written != entry:
        return _manual(config, "The file does not have the expected shape.")
    return Edit(status, content)


def _remove_json(config: ServerConfig, text: str) -> Edit:
    try:
        old = _lookup(config, jsonc.parse(text))
        if not is_ours(old):
            return _not_ours(old)
        content = jsonc.remove(text, config.keys, SERVER_NAME)
        jsonc.parse(content)
    except ValueError:
        return Edit(Status.MANUAL, detail="Remove the 'notewise' server yourself.")
    return Edit(Status.REMOVE, content)


def _not_ours(entry: object) -> Edit:
    if entry is None:
        return Edit(Status.UNCHANGED, detail="Not registered.")
    return Edit(Status.KEPT, detail=_KEPT)


def _toml_block(config: ServerConfig, entry: dict[str, Any]) -> str:
    lines = [f"[{config.keys[0]}.{SERVER_NAME}]"]
    # JSON strings, numbers and arrays of strings are also valid TOML.
    lines += [
        f"{key} = {json.dumps(value, ensure_ascii=False)}"
        for key, value in entry.items()
    ]
    return "\n".join(lines)


def _toml_header(config: ServerConfig) -> re.Pattern[str]:
    name = rf"""["']?{SERVER_NAME}["']?"""
    return re.compile(rf"\s*\[\s*{config.keys[0]}\.{name}\s*(\..*)?\]\s*(#.*)?")


def _without_block(config: ServerConfig, text: str) -> str:
    """Return ``text`` without our table and its sub-tables."""
    header = _toml_header(config)
    kept: list[str] = []
    skipping = False
    for line in text.splitlines():
        if line.lstrip().startswith("["):
            skipping = header.fullmatch(line) is not None
        if not skipping:
            kept.append(line)
    body = "\n".join(kept).rstrip()
    return f"{body}\n" if body else ""


def _minus_entry(config: ServerConfig, document: dict[str, Any]) -> dict[str, Any]:
    table = dict(document.get(config.keys[0], {}))
    table.pop(SERVER_NAME, None)
    rest = {key: value for key, value in document.items() if key != config.keys[0]}
    return rest | ({config.keys[0]: table} if table else {})


def _cut_toml(config: ServerConfig, text: str) -> str:
    """Remove our table, proving nothing else changed.

    Raises:
        ValueError: The entry is written in a way that cannot be cut out.
    """
    content = _without_block(config, text)
    before = tomllib.loads(text)
    after = tomllib.loads(content)
    if _lookup(config, after) is not None or _minus_entry(
        config, before
    ) != _minus_entry(config, after):
        message = "cannot remove the table"
        raise ValueError(message)
    return content


def _register_toml(config: ServerConfig, text: str) -> Edit:
    try:
        old = _lookup(config, tomllib.loads(text))
        entry, status = config.entry, Status.ADD
        if old is not None:
            if settled := _existing(old, config.entry):
                return settled
            entry, status = _refreshed(old, config.entry), Status.UPDATE
            if any(isinstance(value, dict) for value in entry.values()):
                return _manual(config, "The entry has sub-tables.")
            text = _cut_toml(config, text)
        separator = "\n\n" if text.strip() else ""
        content = f"{text.rstrip()}{separator}{_toml_block(config, entry)}\n"
        # Appending is invalid if the table was written inline.
        tomllib.loads(content)
    except ValueError:
        return _manual(config, "The file cannot be edited safely.")
    return Edit(status, content)


def _remove_toml(config: ServerConfig, text: str) -> Edit:
    try:
        old = _lookup(config, tomllib.loads(text))
        if not is_ours(old):
            return _not_ours(old)
        content = _cut_toml(config, text)
    except ValueError:
        return Edit(Status.MANUAL, detail="Remove the 'notewise' server yourself.")
    return Edit(Status.REMOVE, content)


def _yaml_entry(entry: dict[str, Any], indent: str) -> list[str]:
    lines = [f"{indent}{SERVER_NAME}:"]
    lines += [
        f"{indent * 2}{key}: {json.dumps(value, ensure_ascii=False)}"
        for key, value in entry.items()
    ]
    return lines


@dataclass(frozen=True, slots=True)
class _GooseEntry:
    """Where ``extensions`` and our entry sit, as line numbers."""

    extensions: int | None
    indent: str = "  "
    start: int | None = None
    end: int = 0


def _find_goose(lines: list[str]) -> _GooseEntry:
    found = next(
        (n for n, line in enumerate(lines) if _EXTENSIONS.fullmatch(line)), None
    )
    if found is None:
        return _GooseEntry(None)
    block: list[str] = []
    for line in lines[found + 1 :]:
        if line.strip() and not line.startswith((" ", "\t", "#")):
            break
        block.append(line)
    indent = _child_indent(block)
    for offset, line in enumerate(block):
        if line.rstrip() == f"{indent}{SERVER_NAME}:":
            length = 1
            while offset + length < len(block) and block[offset + length].startswith(
                f"{indent} "
            ):
                length += 1
            start = found + 1 + offset
            return _GooseEntry(found, indent, start, start + length)
    return _GooseEntry(found, indent)


def _child_indent(block: list[str]) -> str:
    for line in block:
        content = line.lstrip(" ")
        if content and not content.startswith("#"):
            return line[: len(line) - len(content)]
    return "  "


def _goose_values(lines: list[str]) -> dict[str, str]:
    """Return the scalar ``key: value`` lines of an entry, unquoted."""
    pairs = (line.split(":", 1) for line in lines[1:] if ":" in line)
    return {key.strip(): _unquoted(value.strip()) for key, value in pairs}


def _unquoted(value: str) -> str:
    if value.startswith('"'):
        try:
            return str(json.loads(value))
        except ValueError:
            return value
    return value.strip("'")


def _joined(lines: list[str]) -> str:
    return "\n".join(lines) + "\n"


def _register_goose(config: ServerConfig, text: str) -> Edit:
    """Edit Goose's YAML as lines; NoteWise ships no YAML parser."""
    lines = text.splitlines()
    found = _find_goose(lines)
    if found.extensions is None:
        if any(line.startswith(("extensions:", "{")) for line in lines):
            return _manual(config, "The extensions list is written inline.")
        lines += ["extensions:", *_yaml_entry(config.entry, "  ")]
        return Edit(Status.ADD, _joined(lines))
    entry = _yaml_entry(config.entry, found.indent)
    if found.start is None:
        lines[found.extensions + 1 : found.extensions + 1] = entry
        return Edit(Status.ADD, _joined(lines))
    values = _goose_values(lines[found.start : found.end])
    command = config.entry["cmd"]
    if values.get("cmd") == command:
        return Edit(Status.UNCHANGED)
    if not is_ours(values):
        return Edit(Status.KEPT, detail=_KEPT)
    lines[found.start : found.end] = entry
    return Edit(Status.UPDATE, _joined(lines))


def _remove_goose(config: ServerConfig, text: str) -> Edit:
    del config  # the dispatch signature
    lines = text.splitlines()
    found = _find_goose(lines)
    if found.start is None:
        return Edit(Status.UNCHANGED, detail="Not registered.")
    if not is_ours(_goose_values(lines[found.start : found.end])):
        return Edit(Status.KEPT, detail=_KEPT)
    del lines[found.start : found.end]
    return Edit(Status.REMOVE, _joined(lines))
