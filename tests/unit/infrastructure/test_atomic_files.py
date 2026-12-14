import os
import sys
import tempfile
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from notewise.domain.errors import AppError, ErrorCode
from notewise.infrastructure import atomic_files
from notewise.infrastructure.atomic_files import (
    atomic_write,
    resolve_inside,
    retry_locked,
)


_NAMES = st.text(max_size=40) | st.sampled_from(
    ["..", ".", "", "a/b", "a\\b", "C:", "C:x", "/etc", ".. ", "NUL", "con.txt", "x\0"]
)


def _resolve_or_refuse(root: Path, parts: list[str]) -> Path | None:
    try:
        return resolve_inside(root, *parts)
    except AppError as error:
        if error.code is not ErrorCode.PATH_UNSAFE:
            raise
        return None


@settings(deadline=None, max_examples=300)
@given(parts=st.lists(_NAMES, min_size=1, max_size=4))
def test_resolve_inside_never_escapes(parts):
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory).resolve()
        result = _resolve_or_refuse(root, parts)
        assert result is None or result.relative_to(root).parts == tuple(parts)


@pytest.mark.parametrize("part", ["..", "a/b", "a\\b", "C:", "NUL.md", "x.", ""])
def test_resolve_inside_rejects(tmp_path, part):
    with pytest.raises(AppError) as caught:
        resolve_inside(tmp_path, part)
    assert caught.value.code is ErrorCode.PATH_UNSAFE


def _link_directory(link: Path, target: Path) -> None:
    if sys.platform == "win32":
        import _winapi  # noqa: PLC0415 - Windows only

        _winapi.CreateJunction(str(target), str(link))
    else:
        link.symlink_to(target, target_is_directory=True)


def test_resolve_inside_rejects_linked_directories(tmp_path):
    root = tmp_path / "root"
    outside = tmp_path / "outside"
    root.mkdir()
    outside.mkdir()
    _link_directory(root / "link", outside)

    with pytest.raises(AppError):
        resolve_inside(root, "link", "file.md")


def test_resolve_inside_rejects_file_symlinks(tmp_path):
    try:
        (tmp_path / "link").symlink_to(tmp_path / "target")
    except OSError:
        pytest.skip("symlinks need privileges here")

    with pytest.raises(AppError):
        resolve_inside(tmp_path, "link")


def test_root_itself_may_be_a_link(tmp_path):
    (tmp_path / "real").mkdir()
    _link_directory(tmp_path / "alias", tmp_path / "real")

    result = resolve_inside(tmp_path / "alias", "note.md")

    assert result == (tmp_path / "real").resolve() / "note.md"


@pytest.fixture(params=[True, False], ids=["rename", "hardlink"])
def publish_mode(request, monkeypatch):
    if not request.param:
        monkeypatch.setattr(atomic_files, "_RENAME_IS_EXCLUSIVE", False)
    elif os.name != "nt":
        pytest.skip("rename is only exclusive on Windows")


def test_exclusive_write_keeps_the_existing_file(tmp_path, publish_mode):
    path = tmp_path / "note.md"
    atomic_write(path, b"first", overwrite=False)

    with pytest.raises(AppError) as caught:
        atomic_write(path, b"second", overwrite=False)

    assert caught.value.code is ErrorCode.OUTPUT_EXISTS
    assert path.read_bytes() == b"first"
    assert list(tmp_path.iterdir()) == [path]


def test_exclusive_write_without_hard_links(tmp_path, monkeypatch):
    def refuse(self, target):
        raise OSError("unsupported")

    monkeypatch.setattr(atomic_files, "_RENAME_IS_EXCLUSIVE", False)
    monkeypatch.setattr(Path, "hardlink_to", refuse)
    path = tmp_path / "note.md"

    atomic_write(path, b"data", overwrite=False)

    assert path.read_bytes() == b"data"
    with pytest.raises(AppError):
        atomic_write(path, b"other", overwrite=False)


def test_overwrite_replaces(tmp_path):
    path = tmp_path / "note.md"
    path.write_bytes(b"old")

    atomic_write(path, b"new", overwrite=True)

    assert path.read_bytes() == b"new"


def test_failed_write_leaves_nothing_behind(tmp_path, monkeypatch):
    def fail(descriptor):
        raise OSError("disk full")

    monkeypatch.setattr(os, "fsync", fail)

    with pytest.raises(OSError, match="disk full"):
        atomic_write(tmp_path / "note.md", b"data", overwrite=True)

    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("failures", [2, 100])
def test_retry_locked(monkeypatch, failures):
    monkeypatch.setattr(atomic_files.time, "sleep", lambda seconds: None)
    calls = []

    def operation():
        calls.append(None)
        if len(calls) <= failures:
            raise PermissionError

    if failures > 10:
        with pytest.raises(PermissionError):
            retry_locked(operation)
    else:
        retry_locked(operation)
        assert len(calls) == failures + 1
