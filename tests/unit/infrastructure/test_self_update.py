import io
import json
import os
import sys
from pathlib import Path

import pytest

from notewise.domain.errors import AppError, ErrorCode
from notewise.infrastructure import self_update
from notewise.infrastructure.self_update import (
    Install,
    Method,
    Release,
    detect_install,
    files_in_use,
    latest_version,
    upgrade,
)


def which(name):
    return f"/bin/{name}"


def test_detects_uv_tool_and_respects_a_pin(tmp_path):
    receipt = tmp_path / "uv-receipt.toml"
    receipt.write_text('[tool]\nrequirements = [{ name = "notewise" }]\n', "utf-8")

    found = detect_install(tmp_path, which, source=False)

    assert (found.method, found.runnable) == (Method.UV_TOOL, True)
    assert found.command[1:3] == ("tool", "upgrade")
    receipt.write_text(
        '[tool]\nrequirements = [{ name = "notewise", specifier = "==2.0" }]\n',
        "utf-8",
    )
    pinned = detect_install(tmp_path, which, source=False)
    assert pinned.command[1:3] == ("tool", "install")
    assert pinned.command[-1].startswith("notewise>=")
    # uv would rebuild the environment this program is running from.
    assert pinned.runnable == (os.name != "nt")


def test_a_minimum_version_upgrades_in_place(tmp_path):
    # What the install scripts leave behind.
    (tmp_path / "uv-receipt.toml").write_text(
        '[tool]\nrequirements = [{ name = "notewise", specifier = ">=2" }]\n', "utf-8"
    )

    found = detect_install(tmp_path, which, source=False)

    assert (found.command[1:3], found.runnable) == (("tool", "upgrade"), True)


def test_a_printed_command_is_safe_to_paste():
    assert self_update.printable(("uv", "notewise>=2")) == 'uv "notewise>=2"'


def test_detects_pipx(tmp_path):
    (tmp_path / "pipx_metadata.json").write_text("{}", "utf-8")

    found = detect_install(tmp_path, which, source=False)

    assert found.method is Method.PIPX
    assert "yt-dlp[default]" in found.command


@pytest.mark.parametrize(
    ("folder", "source", "method"),
    [
        ("archive-v0/abc", False, Method.UVX),
        ("venv", False, Method.PIP),
        ("venv", True, Method.SOURCE),
    ],
)
def test_installs_the_user_must_upgrade(tmp_path, folder, source, method):
    found = detect_install(tmp_path / folder, which, source=source)

    assert (found.method, found.runnable) == (method, False)


def test_this_checkout_is_source():
    assert detect_install(which=which).method is Method.SOURCE


def index(monkeypatch, releases, current="1.0"):
    body = json.dumps({"releases": releases}).encode()
    monkeypatch.setattr(
        self_update.urllib.request,
        "urlopen",
        lambda *args, **kwargs: io.BytesIO(body),
    )
    monkeypatch.setattr(self_update, "version", lambda name: current)


@pytest.mark.parametrize(
    ("current", "expected"), [("1.0", "1.5"), ("2.0.0.dev0", "2.0.0rc1")]
)
def test_latest_skips_yanked_and_unwanted_prereleases(monkeypatch, current, expected):
    releases = {
        "1.5": [{}],
        "1.9": [{"yanked": True}],
        "1.8": [],
        "2.0.0rc1": [{}],
    }
    index(monkeypatch, releases, current)

    assert latest_version("notewise") == expected


def test_latest_is_unknown_offline(monkeypatch):
    def refuse(*args, **kwargs):
        raise OSError

    monkeypatch.setattr(self_update.urllib.request, "urlopen", refuse)

    assert latest_version("notewise") is None


def test_both_spellings_of_a_version_are_equal():
    assert not Release("notewise", "2.0.0.dev0", "2.0.0-dev.0").outdated
    assert Release("notewise", "2.0.0.dev0", "2.0.0").outdated


def test_loaded_files_are_counted(tmp_path, monkeypatch):
    for name in ("Lib/a.pyd", "Lib/b.py", "Scripts/python.exe", "Scripts/deno.exe"):
        (tmp_path / name).parent.mkdir(exist_ok=True)
        (tmp_path / name).write_bytes(b"x")

    def locked(self, mode="r", *args, **kwargs):
        raise PermissionError

    monkeypatch.setattr(Path, "open", locked)

    assert files_in_use(tmp_path, windows=True) == 2
    assert files_in_use(tmp_path, windows=False) == 0


def program(code):
    return Install(Method.UV_TOOL, (sys.executable, "-c", code), True)


TARGET = Release("notewise", "1.0", "9.0")


def test_nothing_runs_while_files_are_in_use(monkeypatch):
    monkeypatch.setattr(self_update, "files_in_use", lambda: 3)

    with pytest.raises(AppError) as caught:
        upgrade(program("raise SystemExit('ran')"), TARGET)

    assert caught.value.code is ErrorCode.STATE


def test_successful_upgrade(monkeypatch):
    monkeypatch.setattr(self_update, "files_in_use", lambda: 0)

    assert upgrade(program("pass"), TARGET) == ""


@pytest.mark.parametrize(("installed", "works"), [("9.0", True), ("1.0", False)])
def test_a_locked_launcher_is_checked_not_assumed(monkeypatch, installed, works):
    monkeypatch.setattr(self_update, "files_in_use", lambda: 0)
    monkeypatch.setattr(
        self_update, "_working_version", lambda: self_update.Version(installed)
    )
    failing = program("raise SystemExit('copy failed')")

    if works:
        assert "launcher" in upgrade(failing, TARGET)
    else:
        with pytest.raises(AppError, match="copy failed"):
            upgrade(failing, TARGET)


def test_working_version_is_the_installed_one():
    assert self_update._working_version() is not None


def test_refresh_reports_failure(monkeypatch):
    monkeypatch.setattr(self_update, "_run", lambda *args: "")
    assert self_update.refresh_setup() == ""
    monkeypatch.setattr(self_update, "_run", lambda *args: "boom")
    assert "boom" in self_update.refresh_setup()


def test_missing_program_is_a_failure():
    assert self_update._run(("no-such-program-x",), 5)
