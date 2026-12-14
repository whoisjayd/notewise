"""Cross-platform file names. Compatible with the names 1.x wrote."""

import re
import unicodedata


MAX_COMPONENT_LENGTH = 100
_INVALID = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_WHITESPACE = re.compile(r"\s+")
_RESERVED = re.compile(r"(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(\.|$)", re.IGNORECASE)


def sanitize_filename(name: str) -> str:
    """Return one safe path component, never empty and never a device name."""
    cleaned = _INVALID.sub("", name)
    # APFS refuses names holding unassigned code points; no system needs them.
    cleaned = "".join(c for c in cleaned if unicodedata.category(c) not in {"Cn", "Cs"})
    cleaned = _WHITESPACE.sub(" ", cleaned).strip().rstrip(".")
    if _RESERVED.match(cleaned):
        cleaned = f"_{cleaned}"
    cleaned = cleaned[:MAX_COMPONENT_LENGTH].rstrip(" .")
    return cleaned or "untitled"


def utf16_length(value: str) -> int:
    """Return the length Windows uses for path limits."""
    return len(value.encode("utf-16-le")) // 2


def truncate_utf16(value: str, limit: int) -> str:
    """Cut ``value`` to at most ``limit`` UTF-16 units, never splitting a character."""
    if utf16_length(value) <= limit:
        return value
    encoded = value.encode("utf-16-le")[: max(limit, 0) * 2]
    return encoded.decode("utf-16-le", errors="ignore").rstrip(" .")
