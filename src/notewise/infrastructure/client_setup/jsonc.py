"""Add or remove one member of a JSON file, leaving every other byte alone.

Editor settings are often JSON with comments and trailing commas, and rewriting
them would lose both.
"""

import json
import re
from dataclasses import dataclass
from typing import Any


_TOKEN = re.compile(r'"(?:\\.|[^"\\\n])*"|//[^\n]*|/\*.*?\*/|[,}\]]|.', re.DOTALL)
_DECODER = json.JSONDecoder()


@dataclass(frozen=True, slots=True)
class _Member:
    key: str
    start: int
    value_start: int
    end: int


def parse(text: str) -> Any:  # noqa: ANN401
    """Parse JSON that may hold comments and trailing commas.

    Raises:
        ValueError: The text is not JSON even then.
    """
    return json.loads(_blank_trailing_commas(_blank_comments(text)))


def insert(text: str, keys: tuple[str, ...], name: str, value: object) -> str:
    """Return ``text`` with ``name`` added to the object at ``keys``.

    Missing objects along ``keys`` are created.

    Raises:
        ValueError: A step of ``keys`` exists and is not an object.
    """
    if not text.strip():
        text = "{}\n"
    plain = _blank_trailing_commas(_blank_comments(text))
    position = _root(plain)
    for depth, key in enumerate(keys):
        found = _find(plain, position, key)
        if found is None:
            for missing in reversed(keys[depth + 1 :]):
                value = {name: value}
                name = missing
            value, name = {name: value}, key
            break
        if plain[found.value_start] != "{":
            message = f"{key} is not an object"
            raise ValueError(message)
        position = found.value_start
    return _add_member(text, plain, position, name, value)


def remove(text: str, keys: tuple[str, ...], name: str) -> str:
    """Return ``text`` without the member ``name`` of the object at ``keys``."""
    commentless = _blank_comments(text)
    plain = _blank_trailing_commas(commentless)
    position = _root(plain)
    for key in keys:
        found = _find(plain, position, key)
        if found is None:
            return text
        position = found.value_start
    member = _find(plain, position, name)
    if member is None:
        return text
    start, end = member.start, member.end
    after = _skip_space(commentless, end)
    if commentless[after : after + 1] == ",":
        end = after + 1
    else:
        before = len(commentless[:start].rstrip()) - 1
        if commentless[before] == ",":
            text = text[:before] + " " + text[before + 1 :]
    # Take the whole line when nothing else is on it.
    line = text.rfind("\n", 0, start) + 1
    if not text[line:start].strip():
        start = line
        newline = text.find("\n", end)
        if newline >= 0 and not text[end:newline].strip():
            end = newline + 1
    result = text[:start] + text[end:]
    # A comma blanked above leaves a space before the line break.
    return re.sub(r"[ \t]+(?=\r?\n)", "", result) if result != text else text


def _add_member(text: str, plain: str, opening: int, name: str, value: object) -> str:
    newline = "\r\n" if "\r\n" in text else "\n"
    line = text.rfind("\n", 0, opening) + 1
    outer = text[line : len(text) - len(text[line:].lstrip(" \t"))]
    first = _skip_space(plain, opening + 1)
    empty = plain[first] == "}"
    inner = outer + "  "
    if not empty:
        own_line = text.rfind("\n", 0, first) + 1
        if not text[own_line:first].strip():
            inner = text[own_line:first]
    body = json.dumps(value, indent=2, ensure_ascii=False)
    body = body.replace("\n", newline + inner)
    member = f"{newline}{inner}{json.dumps(name, ensure_ascii=False)}: {body}"
    head, tail = text[: opening + 1], text[opening + 1 :]
    if not empty:
        return f"{head}{member},{tail}"
    closing = tail if tail[:1] in "\r\n" else f"{newline}{outer}{tail.lstrip(' ')}"
    return f"{head}{member}{closing}"


def _root(plain: str) -> int:
    position = _skip_space(plain, 0)
    if plain[position : position + 1] != "{":
        message = "the file does not hold an object"
        raise ValueError(message)
    return position


def _find(plain: str, opening: int, name: str) -> _Member | None:
    """Return the member ``name`` of the object that starts at ``opening``."""
    position = _skip_space(plain, opening + 1)
    while plain[position] != "}":
        key, after = _DECODER.raw_decode(plain, position)
        value_start = _skip_space(plain, _skip_space(plain, after) + 1)
        _, end = _DECODER.raw_decode(plain, value_start)
        if key == name:
            return _Member(key, position, value_start, end)
        position = _skip_space(plain, end)
        if plain[position] == ",":
            position = _skip_space(plain, position + 1)
    return None


def _skip_space(text: str, position: int) -> int:
    while position < len(text) and text[position] in " \t\r\n":
        position += 1
    return position


def _blank_comments(text: str) -> str:
    """Replace comments with spaces, so positions do not move."""
    return _TOKEN.sub(
        lambda match: (
            re.sub(r"[^\r\n]", " ", match[0])
            if match[0].startswith(("//", "/*"))
            else match[0]
        ),
        text,
    )


def _blank_trailing_commas(text: str) -> str:
    tokens = [match[0] for match in _TOKEN.finditer(text)]
    previous = None
    for index, token in enumerate(tokens):
        if token.isspace():
            continue
        if token in ("}", "]") and previous is not None and tokens[previous] == ",":
            tokens[previous] = " "
        previous = index
    return "".join(tokens)
