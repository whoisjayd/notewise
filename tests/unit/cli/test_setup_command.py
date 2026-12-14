import json

import pytest
from typer.testing import CliRunner

from notewise.cli.app import app


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    """Point every location at a temporary folder; never touch the real home."""
    for name in (
        "CLAUDE_CONFIG_DIR",
        "CODEX_HOME",
        "COPILOT_HOME",
        "KIRO_HOME",
        "CLINE_MCP_SETTINGS_PATH",
        "XDG_CONFIG_HOME",
    ):
        monkeypatch.delenv(name, raising=False)
    for name in ("HOME", "USERPROFILE", "APPDATA"):
        monkeypatch.setenv(name, str(tmp_path))
    monkeypatch.setenv("PATH", str(tmp_path / "bin"))
    monkeypatch.setenv("NOTEWISE_HOME", str(tmp_path / "nw"))
    monkeypatch.setenv("NOTEWISE_OUTPUT_DIR", str(tmp_path / "notes"))
    # Never ask the real package index.
    monkeypatch.setenv("NOTEWISE_PYPI_URL", "http://127.0.0.1:9")
    # Windows also searches the current folder for programs.
    monkeypatch.chdir(tmp_path)
    return tmp_path


def invoke(*args, input=None):
    return CliRunner().invoke(app, list(args), input=input)


def test_setup_asks_first(home):
    config = home / ".cursor" / "mcp.json"

    refused = invoke("setup", "--client", "cursor", input="n\n")
    assert "add" in refused.stdout
    assert not config.exists()

    accepted = invoke("setup", "--client", "cursor", input="y\n")
    assert accepted.exit_code == 0, accepted.output
    assert config.is_file()


def test_json_applies_only_with_yes(home):
    planned = json.loads(invoke("setup", "--client", "codex", "--json").stdout)
    assert planned["applied"] is False
    assert not (home / ".codex").exists()

    done = invoke("setup", "--client", "codex", "--json", "--yes")
    assert json.loads(done.stdout)["applied"] is True
    assert (home / ".codex" / "config.toml").is_file()


def test_nothing_detected():
    assert "no supported coding agent" in invoke("setup").stdout


def test_unknown_client():
    assert invoke("setup", "--client", "nano").exit_code == 2


def test_unreadable_config_fails(home):
    (home / ".cursor" / "mcp.json").mkdir(parents=True)

    result = invoke("setup", "--client", "cursor", "--yes")

    assert result.exit_code == 1
    assert "failed" in result.stdout


def test_doctor():
    plain = invoke("doctor")
    data = json.loads(invoke("doctor", "--json").stdout)

    assert plain.exit_code == 0, plain.output
    assert "notewise" in plain.stdout
    assert {"name", "level", "detail"} == set(data["checks"][0])


def test_applied_changes_read_as_done_and_name_the_backup(home):
    config = home / ".cursor" / "mcp.json"
    config.parent.mkdir()
    config.write_text("{}", encoding="utf-8")

    result = invoke("setup", "--client", "cursor", "--yes")

    applied = result.stdout.split("\n\n")[-1]
    assert "added" in applied
    assert f"Backup: {config}.notewise-backup" in applied


def test_remove_undoes_setup(home):
    invoke("setup", "--client", "cursor", "--yes")

    result = invoke("setup", "--remove", "--yes")

    assert "removed" in result.stdout
    assert "notewise" not in (home / ".cursor" / "mcp.json").read_text("utf-8")


def test_refresh_cannot_be_combined():
    assert invoke("setup", "--refresh", "--remove").exit_code == 2
    assert invoke("setup", "--refresh", "--yes").exit_code == 0


def test_unsupported_agents_are_listed(home):
    (home / ".warp").mkdir()

    assert "skipped" in invoke("setup").stdout
