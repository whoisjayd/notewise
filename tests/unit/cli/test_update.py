import json
import os
import subprocess
import sys

import pytest
from typer.testing import CliRunner

from notewise.cli.app import app
from notewise.infrastructure import self_update
from notewise.infrastructure.self_update import Install, Method, Release


@pytest.fixture
def world(monkeypatch):
    """A newer release exists and uv manages the install."""
    state = {
        "latest": "9.0",
        "install": Install(Method.UV_TOOL, ("uv", "tool", "upgrade"), True),
        "upgraded": [],
    }
    monkeypatch.setattr(
        self_update,
        "releases",
        lambda: (
            Release("notewise", "1.0", state["latest"]),
            Release("yt-dlp", "1.0", state["latest"]),
        ),
    )
    monkeypatch.setattr(self_update, "detect_install", lambda: state["install"])
    monkeypatch.setattr(
        self_update, "upgrade", lambda *args: state["upgraded"].append(args) or ""
    )
    monkeypatch.setattr(self_update, "refresh_setup", lambda: "")
    return state


def invoke(*args, input=None):
    return CliRunner().invoke(app, ["update", *args], input=input)


def test_asks_before_upgrading(world):
    assert invoke(input="n\n").exit_code == 0
    assert world["upgraded"] == []

    assert "Updated." in invoke(input="y\n").stdout
    assert len(world["upgraded"]) == 1


@pytest.mark.parametrize("args", [["--check"], ["--check", "--yes"], ["--json"]])
def test_checking_changes_nothing(world, args):
    result = invoke(*args)

    assert result.exit_code == 0
    assert world["upgraded"] == []


def test_json_with_yes_applies(world):
    report = json.loads(invoke("--json", "--yes").stdout)

    assert report["applied"] is True
    assert report["update_available"] is True
    assert report["command"] == ["uv", "tool", "upgrade"]


def test_prints_the_command_it_cannot_run(world):
    world["install"] = Install(Method.PIP, ("python", "-m", "pip"), False)

    result = invoke("--yes")

    assert "Run this to upgrade: python -m pip" in result.stdout
    assert world["upgraded"] == []


def test_up_to_date(world):
    world["latest"] = "1.0"

    assert "Already up to date." in invoke("--yes").stdout


def test_offline_is_an_error_here(world):
    world["latest"] = None

    result = invoke("--check", "--json")

    assert result.exit_code == 11
    assert json.loads(result.stdout)["error"]["retryable"] is True


def test_update_loads_no_compiled_extension(tmp_path):
    # Windows cannot replace a loaded file; uv then leaves a broken install.
    # The command itself runs, because parsing options can import things too.
    program = """
import atexit, sys
from notewise.cli.app import main

atexit.register(lambda: print([
    name for name, module in list(sys.modules.items())
    if str(getattr(module, "__file__", "") or "").endswith((".pyd", ".so"))
    and "site-packages" in module.__file__
]))
sys.argv = ["notewise", "update", "--check"]
main()
"""
    offline = {
        **os.environ,
        "NOTEWISE_PYPI_URL": tmp_path.as_uri(),
        "NOTEWISE_HOME": str(tmp_path),
    }
    result = subprocess.run(  # noqa: S603 - our interpreter, fixed code
        [sys.executable, "-c", program],
        check=False,
        capture_output=True,
        text=True,
        env=offline,
    )

    assert result.stdout.splitlines()[-1] == "[]", result.stderr
