from pathlib import Path

import pytest

from notewise.domain.errors import AppError, ErrorCode
from notewise.infrastructure import transcript_files
from notewise.infrastructure.transcript_files import LocalTranscriptReader


def read(path):
    return LocalTranscriptReader().read(str(path))


@pytest.mark.parametrize("name", ["a.srt", "a.VTT", "a.txt"])
def test_reads_utf8_with_bom(tmp_path, name):
    (tmp_path / name).write_bytes(b"\xef\xbb\xbfone\r\ntwo \xc3\xa9")

    assert read(tmp_path / name) == "one\ntwo é"


@pytest.mark.parametrize(
    ("name", "content"),
    [("a.md", b"x"), ("a.txt", b"\xff\xfe\x00"), ("big.txt", b"x" * 11)],
)
def test_rejects(tmp_path, monkeypatch, name, content):
    monkeypatch.setattr(transcript_files, "MAX_TRANSCRIPT_BYTES", 10)
    (tmp_path / name).write_bytes(content)

    with pytest.raises(AppError) as caught:
        read(tmp_path / name)

    assert caught.value.code is ErrorCode.INVALID_INPUT


def test_missing_file(tmp_path):
    with pytest.raises(AppError) as caught:
        read(tmp_path / "none.txt")

    assert caught.value.code is ErrorCode.NOT_FOUND


def test_directory_and_bad_path(tmp_path):
    (tmp_path / "d.txt").mkdir()

    for path in (tmp_path / "d.txt", "bad\0.txt"):
        with pytest.raises(AppError) as caught:
            read(path)
        assert caught.value.code is ErrorCode.INVALID_INPUT


def test_symlink_is_refused(tmp_path):
    (tmp_path / "secret").write_text("secret")
    try:
        (tmp_path / "a.txt").symlink_to(tmp_path / "secret")
    except OSError:
        pytest.skip("symlinks need privileges here")

    with pytest.raises(AppError):
        read(tmp_path / "a.txt")


def test_a_home_that_cannot_be_found_is_invalid_input(monkeypatch):
    def fail(_path):
        raise RuntimeError("Could not determine home directory.")

    monkeypatch.setattr(Path, "expanduser", fail)

    with pytest.raises(AppError) as caught:
        LocalTranscriptReader().read("~ghost/a.txt")

    assert caught.value.code is ErrorCode.INVALID_INPUT
