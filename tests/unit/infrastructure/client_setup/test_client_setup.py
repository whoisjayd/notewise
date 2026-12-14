import json
import sys
import tomllib
from pathlib import Path

import pytest

from notewise import __version__
from notewise.domain.errors import AppError
from notewise.infrastructure.client_setup.clients import CLIENTS
from notewise.infrastructure.client_setup.config_files import Status
from notewise.infrastructure.client_setup.environment import Environment
from notewise.infrastructure.client_setup.planner import (
    apply_steps,
    plan_setup,
    select_clients,
    server_command,
)
from notewise.infrastructure.client_setup.skill_install import MARKER


# Claude Code registers through its own command, so it is tested on its own.
FILE_CLIENTS = tuple(client.id for client in CLIENTS if client.id != "claude-code")
NOTEWISE = str(Path("/opt/bin/notewise").absolute())


def environment(home, found=("notewise",), variables=None, windows=False):
    programs = {name: f"/opt/bin/{name}" for name in found}
    return Environment(home, variables or {}, programs.get, windows, mac=False)


def setup(env, *clients):
    return apply_steps(plan_setup(env, select_clients(env, clients)))


def server(changes, client):
    [change] = [c for c in changes if c.kind == "server" and client in c.clients]
    return change


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_every_client_is_set_up_once_and_stays(tmp_path):
    env = environment(tmp_path)

    first = setup(env, *FILE_CLIENTS)
    second = setup(env, *FILE_CLIENTS)

    assert {change.status for change in first} == {Status.ADDED}
    assert {change.status for change in second} == {Status.UNCHANGED}


def test_written_formats(tmp_path):
    setup(environment(tmp_path), *FILE_CLIENTS)
    entry = {"command": NOTEWISE, "args": ["mcp"]}

    def servers(*parts):
        return read(tmp_path.joinpath(*parts))["mcpServers"]["notewise"]

    assert servers(".cursor", "mcp.json") == {"type": "stdio", **entry}
    assert servers(".gemini", "settings.json") == entry
    assert servers(".gemini", "config", "mcp_config.json") == entry
    assert servers(".copilot", "mcp-config.json") == {
        "type": "local",
        "tools": ["*"],
        **entry,
    }
    assert servers(".kiro", "settings", "mcp.json") == entry
    assert servers(".cline", "data", "settings", "cline_mcp_settings.json") == entry
    amp = read(tmp_path / ".config" / "amp" / "settings.json")
    assert amp["amp.mcpServers"]["notewise"] == entry
    opencode = read(tmp_path / ".config" / "opencode" / "opencode.json")
    assert opencode["mcp"]["notewise"]["command"] == [NOTEWISE, "mcp"]
    for folder in (".codex", ".grok"):
        config = tomllib.loads((tmp_path / folder / "config.toml").read_text("utf-8"))
        assert config["mcp_servers"]["notewise"] == {
            **entry,
            "startup_timeout_sec": 60,
        }
    goose = (tmp_path / ".config" / "goose" / "config.yaml").read_text("utf-8")
    assert goose.startswith('extensions:\n  notewise:\n    type: "stdio"\n')
    for folder in (".agents", ".cline", ".kiro"):
        assert (tmp_path / folder / "skills" / "video-notes" / "SKILL.md").is_file()


def test_existing_json_is_kept_and_backed_up(tmp_path):
    path = tmp_path / ".cursor" / "mcp.json"
    path.parent.mkdir()
    original = '{"mcpServers": {"other": {"command": "x"}}, "keep": "é"}'
    path.write_text(original, encoding="utf-8")

    setup(environment(tmp_path), "cursor")

    assert set(read(path)["mcpServers"]) == {"other", "notewise"}
    assert read(path)["keep"] == "é"
    backup = path.with_name("mcp.json.notewise-backup")
    assert backup.read_text(encoding="utf-8") == original


@pytest.mark.parametrize(
    ("client", "file", "text", "status"),
    [
        ("cursor", ".cursor/mcp.json", "{ nope", Status.MANUAL),
        ("cursor", ".cursor/mcp.json", '{"mcpServers": []}', Status.MANUAL),
        ("cursor", ".cursor/mcp.json", "[1]", Status.MANUAL),
        (
            "cursor",
            ".cursor/mcp.json",
            '{"mcpServers": {"notewise": {"command": "mine"}}}',
            Status.KEPT,
        ),
        ("codex", ".codex/config.toml", "not = [toml", Status.MANUAL),
        ("codex", ".codex/config.toml", "mcp_servers = {}\n", Status.MANUAL),
        (
            "codex",
            ".codex/config.toml",
            '[mcp_servers.notewise]\ncommand = "mine"\n',
            Status.KEPT,
        ),
        ("goose", ".config/goose/config.yaml", "extensions: {}\n", Status.MANUAL),
        (
            "goose",
            ".config/goose/config.yaml",
            "extensions:\n  notewise:\n    cmd: mine\n",
            Status.KEPT,
        ),
    ],
)
def test_files_that_must_not_change(tmp_path, client, file, text, status):
    path = tmp_path / file
    path.parent.mkdir(parents=True)
    path.write_text(text, encoding="utf-8")

    change = server(setup(environment(tmp_path), client), client)

    assert change.status is status
    assert change.detail
    assert path.read_text(encoding="utf-8") == text


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "GOOSE_MODEL: x\nextensions:\n    # mine\n    dev:\n        cmd: a\nz: 1\n",
            "GOOSE_MODEL: x\nextensions:\n    notewise:\n        type: ",
        ),
        ("GOOSE_MODEL: x\n", "GOOSE_MODEL: x\nextensions:\n  notewise:\n"),
    ],
)
def test_goose_insertion(tmp_path, text, expected):
    path = tmp_path / ".config" / "goose" / "config.yaml"
    path.parent.mkdir(parents=True)
    path.write_text(text, encoding="utf-8")

    setup(environment(tmp_path), "goose")

    assert path.read_text(encoding="utf-8").startswith(expected)


def test_opencode_v2_and_commented_config(tmp_path):
    path = tmp_path / ".config" / "opencode" / "opencode.json"
    path.parent.mkdir(parents=True)
    path.write_text('{"mcp": {"servers": {}}}', encoding="utf-8")

    setup(environment(tmp_path), "opencode")

    assert read(path)["mcp"]["servers"]["notewise"] == {
        "type": "local",
        "command": [NOTEWISE, "mcp"],
    }
    commented = path.with_suffix(".jsonc")
    commented.write_text("{ // mine\n}", encoding="utf-8")
    change = server(setup(environment(tmp_path), "opencode"), "opencode")
    assert (change.status, change.target) == (Status.ADDED, str(commented))
    assert "// mine" in commented.read_text(encoding="utf-8")


def test_goose_uses_appdata_on_windows(tmp_path):
    env = environment(
        tmp_path, variables={"APPDATA": str(tmp_path / "r")}, windows=True
    )

    change = server(setup(env, "goose"), "goose")

    assert Path(change.target) == tmp_path / "r/Block/goose/config/config.yaml"


def test_users_own_skill_is_not_replaced(tmp_path):
    skill = tmp_path / ".agents" / "skills" / "video-notes"
    skill.mkdir(parents=True)
    (skill / "SKILL.md").write_text("mine", encoding="utf-8")

    changes = setup(environment(tmp_path), "codex")

    assert changes[0].status is Status.KEPT
    assert (skill / "SKILL.md").read_text(encoding="utf-8") == "mine"


def test_our_old_skill_is_updated(tmp_path):
    env = environment(tmp_path)
    setup(env, "codex")
    skill = tmp_path / ".agents" / "skills" / "video-notes"
    (skill / "SKILL.md").write_text("old", encoding="utf-8")
    (skill / "gone.md").write_text("old", encoding="utf-8")
    outside = tmp_path / "outside.txt"
    outside.write_text("safe", encoding="utf-8")
    (skill / MARKER).write_text(
        json.dumps(["gone.md", "../../../outside.txt"]), encoding="utf-8"
    )

    changes = setup(env, "codex")

    assert changes[0].status is Status.UPDATED
    assert not (skill / "gone.md").exists()
    assert outside.exists()
    assert (skill / "SKILL.md").read_text(encoding="utf-8") != "old"


def test_claude_registers_through_its_command(tmp_path):
    programs = {"notewise": NOTEWISE, "claude": sys.executable}
    variables = {"SYSTEMROOT": "C:\\Windows"}
    env = Environment(tmp_path, variables, programs.get)
    steps = plan_setup(env, select_clients(env, ["claude-code"]))

    assert steps[1].change.detail.startswith(
        "Runs: claude mcp add --scope user notewise --"
    )
    # Python treats "mcp" as a script that does not exist, so the command fails.
    change = server(apply_steps(steps), "claude-code")
    assert change.status is Status.FAILED
    assert "exited" in change.detail


@pytest.mark.parametrize(
    ("registered", "status"),
    [({"command": NOTEWISE, "args": ["mcp"]}, Status.UNCHANGED), (None, Status.MANUAL)],
)
def test_claude_without_its_command(tmp_path, registered, status):
    config = tmp_path / "account"
    config.mkdir()
    if registered:
        (config / ".claude.json").write_text(
            json.dumps({"mcpServers": {"notewise": registered}}), encoding="utf-8"
        )
    env = environment(tmp_path, variables={"CLAUDE_CONFIG_DIR": str(config)})

    changes = setup(env, "claude-code")

    assert server(changes, "claude-code").status is status
    assert (config / "skills" / "video-notes" / "SKILL.md").is_file()


def test_detection(tmp_path):
    assert select_clients(environment(tmp_path)) == ()
    (tmp_path / ".kiro").mkdir()

    found = select_clients(environment(tmp_path, found=("codex",)))

    assert [client.id for client in found] == ["codex", "kiro"]


def test_unknown_client(tmp_path):
    with pytest.raises(AppError):
        select_clients(environment(tmp_path), ["nano"])


@pytest.mark.parametrize(
    "found",
    [{}, {"notewise": "/c/uv/cache/archive-v0/x/bin/notewise"}],
)
def test_command_falls_back_to_uvx(tmp_path, found):
    env = Environment(tmp_path, {}, found.get)

    assert server_command(env) == (
        "uvx",
        "--from",
        f"notewise=={__version__}",
        "notewise",
        "mcp",
    )


def test_the_running_installation_wins_over_an_older_one_on_path(tmp_path):
    env = Environment(
        tmp_path, {}, {"notewise": "old/notewise"}.get, own="new/notewise"
    )

    assert server_command(env) == (str(Path("new/notewise").absolute()), "mcp")


@pytest.mark.parametrize("newline", [b"\r\n", b"\n"])
def test_a_config_file_keeps_its_line_endings(tmp_path, newline):
    path = tmp_path / ".cursor" / "mcp.json"
    path.parent.mkdir(parents=True)
    path.write_bytes(newline.join([b"{", b'  "mcpServers": {}', b"}", b""]))

    setup(environment(tmp_path), "cursor")

    written = path.read_bytes()
    assert b"notewise" in written
    assert written.count(b"\n") == written.count(newline)
