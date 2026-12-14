import json
import subprocess
import tomllib
from pathlib import Path

import pytest

from notewise.infrastructure.client_setup import planner
from notewise.infrastructure.client_setup.clients import CLIENTS
from notewise.infrastructure.client_setup.config_files import Status
from notewise.infrastructure.client_setup.environment import Environment
from notewise.infrastructure.client_setup.planner import (
    apply_steps,
    plan_refresh,
    plan_removal,
    plan_setup,
    select_clients,
    unsupported_clients,
)


FILE_CLIENTS = tuple(client.id for client in CLIENTS if client.id != "claude-code")
NOTEWISE = str(Path("/opt/bin/notewise").absolute())


def environment(home, found=("notewise",), variables=None):
    programs = {name: name if "/" in name else f"/opt/bin/{name}" for name in found}
    return Environment(home, variables or {}, programs.get, False, mac=False)


def setup(env, *clients):
    return apply_steps(plan_setup(env, select_clients(env, clients)))


def remove(env, *clients):
    return apply_steps(plan_removal(env, select_clients(env, clients)))


def snapshot(home):
    return {
        path.relative_to(home).as_posix(): path.read_text(encoding="utf-8")
        for path in home.rglob("*")
        if path.is_file() and not path.name.endswith(".notewise-backup")
    }


def servers(changes):
    return {c.clients[0]: c.status for c in changes if c.kind == "server"}


OTHERS = {
    ".cursor/mcp.json": '{\n  "mcpServers": {\n    "other": {}\n  }\n}\n',
    ".codex/config.toml": 'model = "x"\n\n[mcp_servers.other]\ncommand = "o"\n',
    ".config/goose/config.yaml": "extensions:\n  other:\n    cmd: o\n",
}


def test_removal_undoes_setup_and_keeps_other_entries(tmp_path):
    for name, text in OTHERS.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True)
        path.write_text(text, encoding="utf-8")
    env = environment(tmp_path)

    setup(env, *FILE_CLIENTS)
    changes = remove(env, *FILE_CLIENTS)

    assert {change.status for change in changes} == {Status.REMOVED}
    after = snapshot(tmp_path)
    for name, text in OTHERS.items():
        assert after[name] == text
    assert not any("notewise" in text for text in after.values())
    assert not (tmp_path / ".agents" / "skills" / "video-notes").exists()


def test_removal_with_nothing_installed(tmp_path):
    changes = remove(environment(tmp_path), *FILE_CLIENTS)

    assert {change.status for change in changes} == {Status.UNCHANGED}
    assert snapshot(tmp_path) == {}


def test_shared_skill_stays_for_other_clients(tmp_path):
    (tmp_path / ".codex").mkdir()
    (tmp_path / ".cursor").mkdir()
    env = environment(tmp_path)
    setup(env, "codex", "cursor")

    changes = remove(env, "codex")

    assert changes[0].status is Status.KEPT
    assert "cursor" in changes[0].detail
    assert servers(changes) == {"codex": Status.REMOVED}


def test_users_files_survive_removal(tmp_path):
    env = environment(tmp_path)
    setup(env, "codex")
    mine = tmp_path / ".agents" / "skills" / "video-notes" / "mine.md"
    mine.write_text("x", encoding="utf-8")

    remove(env, "codex")

    assert [path.name for path in mine.parent.iterdir()] == ["mine.md"]


@pytest.mark.parametrize(
    ("client", "file", "text"),
    [
        (
            "cursor",
            ".cursor/mcp.json",
            '{"mcpServers": {"notewise": {"command": "me"}}}',
        ),
        ("codex", ".codex/config.toml", '[mcp_servers.notewise]\ncommand = "me"\n'),
        (
            "goose",
            ".config/goose/config.yaml",
            "extensions:\n  notewise:\n    cmd: me\n",
        ),
    ],
)
def test_someone_elses_entry_is_never_removed(tmp_path, client, file, text):
    path = tmp_path / file
    path.parent.mkdir(parents=True)
    path.write_text(text, encoding="utf-8")

    changes = remove(environment(tmp_path), client)

    assert servers(changes) == {client: Status.KEPT}
    assert path.read_text(encoding="utf-8") == text


def test_our_stale_entry_is_updated_and_keeps_extra_keys(tmp_path):
    cursor = tmp_path / ".cursor" / "mcp.json"
    codex = tmp_path / ".codex" / "config.toml"
    cursor.parent.mkdir()
    codex.parent.mkdir()
    old = ["--from", "notewise==1.0", "notewise", "mcp"]
    entry = {"command": "uvx", "args": old, "env": {"A": "1"}}
    cursor.write_text(json.dumps({"mcpServers": {"notewise": entry}}), "utf-8")
    codex.write_text(
        f'[mcp_servers.notewise]\ncommand = "uvx"\nargs = {json.dumps(old)}\n', "utf-8"
    )

    changes = setup(environment(tmp_path), "cursor", "codex")

    assert servers(changes) == {"cursor": Status.UPDATED, "codex": Status.UPDATED}
    updated = json.loads(cursor.read_text("utf-8"))["mcpServers"]["notewise"]
    assert (updated["command"], updated["env"]) == (NOTEWISE, {"A": "1"})
    toml = tomllib.loads(codex.read_text("utf-8"))["mcp_servers"]["notewise"]
    assert toml["command"] == NOTEWISE
    assert Path(changes[-1].backup).read_text("utf-8").startswith("[mcp_servers")


def test_goose_stale_entry_is_replaced_then_removed(tmp_path):
    path = tmp_path / ".config" / "goose" / "config.yaml"
    path.parent.mkdir(parents=True)
    path.write_text(
        "extensions:\n  notewise:\n    cmd: /old/notewise\n  z:\n    cmd: z\n", "utf-8"
    )
    env = environment(tmp_path)

    assert servers(setup(env, "goose")) == {"goose": Status.UPDATED}
    assert servers(remove(env, "goose")) == {"goose": Status.REMOVED}

    assert path.read_text("utf-8") == "extensions:\n  z:\n    cmd: z\n"


def test_refresh_only_touches_what_is_installed(tmp_path):
    (tmp_path / ".codex").mkdir()
    (tmp_path / ".cursor").mkdir()
    env = environment(tmp_path)
    assert plan_refresh(env) == ()
    setup(env, "codex")
    skill = tmp_path / ".agents" / "skills" / "video-notes" / "SKILL.md"
    skill.write_text("old", encoding="utf-8")

    changes = apply_steps(plan_refresh(env))

    assert [change.kind for change in changes] == ["skill"]
    assert not (tmp_path / ".cursor" / "mcp.json").exists()


def test_unsupported_agents_are_reported(tmp_path):
    (tmp_path / ".warp").mkdir()

    assert unsupported_clients(environment(tmp_path)) == ("warp",)


class FakeCli:
    """Stands in for the clients' own commands."""

    def __init__(self, monkeypatch, *, fail=False, then=None):
        self.calls = []
        self.fail = fail
        self.then = then
        monkeypatch.setattr(planner, "_run", self)

    def __call__(self, command, env):
        self.calls.append(command)
        if self.fail:
            message = "unknown command"
            raise subprocess.SubprocessError(message)
        if self.then:
            self.then(command)


def test_official_command_is_preferred(tmp_path, monkeypatch):
    config = tmp_path / ".codex" / "config.toml"

    def add(command):
        config.parent.mkdir(exist_ok=True)
        config.write_text(f'[mcp_servers.notewise]\ncommand = "{command[5]}"\n')

    cli = FakeCli(monkeypatch, then=add)
    env = environment(tmp_path, found=("codex",))

    changes = setup(env, "codex")

    assert cli.calls[0][:5] == ["/opt/bin/codex", "mcp", "add", "notewise", "--"]
    assert servers(changes) == {"codex": Status.ADDED}
    assert "startup_timeout_sec = 60" in config.read_text()


def test_file_is_edited_when_the_command_fails(tmp_path, monkeypatch):
    cli = FakeCli(monkeypatch, fail=True)
    env = environment(tmp_path, found=("codex", "notewise"))

    assert servers(setup(env, "codex")) == {"codex": Status.ADDED}
    assert servers(remove(env, "codex")) == {"codex": Status.REMOVED}

    assert len(cli.calls) == 2
    assert "notewise" not in (tmp_path / ".codex" / "config.toml").read_text()


@pytest.mark.parametrize(
    ("client", "program", "found"),
    [
        # No "--" in these commands, so server options would be misread.
        ("antigravity", "/opt/bin/agy", ("agy",)),
        # cmd.exe would mangle the JSON argument.
        ("vscode", "c:/x/code.cmd", ()),
        # 1.x of OpenCode has no such command.
        ("opencode", "/opt/bin/opencode", ("opencode", "notewise")),
    ],
)
def test_unsafe_commands_edit_the_file(tmp_path, monkeypatch, client, program, found):
    cli = FakeCli(monkeypatch)
    programs = {name: f"/opt/bin/{name}" for name in found} | {"code": program}
    env = Environment(tmp_path, {}, programs.get, False, mac=False)

    assert servers(setup(env, client)) == {client: Status.ADDED}
    assert cli.calls == []


@pytest.mark.parametrize("client", ["vscode", "antigravity", "qwen", "gemini"])
def test_command_shapes(tmp_path, monkeypatch, client):
    cli = FakeCli(monkeypatch)
    env = environment(tmp_path, found=("code", "agy", "qwen", "gemini", "notewise"))

    setup(env, client)

    assert "notewise" in " ".join(cli.calls[0])


def test_claude_update_and_removal(tmp_path, monkeypatch):
    config = tmp_path / ".claude.json"
    stale = {"command": "/old/notewise", "args": ["mcp"]}
    config.write_text(json.dumps({"mcpServers": {"notewise": stale}}), "utf-8")
    cli = FakeCli(monkeypatch)
    env = environment(tmp_path, found=("claude", "notewise"))

    assert servers(setup(env, "claude-code")) == {"claude-code": Status.UPDATED}
    assert servers(remove(env, "claude-code")) == {"claude-code": Status.REMOVED}

    assert [call[2] for call in cli.calls] == ["remove", "add", "remove"]


@pytest.mark.parametrize(
    ("registered", "status"),
    [({"command": "/x/other"}, Status.KEPT), (None, Status.UNCHANGED)],
)
def test_claude_entries_that_are_not_ours(tmp_path, monkeypatch, registered, status):
    servers_block = {"notewise": registered} if registered else {}
    (tmp_path / ".claude.json").write_text(
        json.dumps({"mcpServers": servers_block}), "utf-8"
    )
    FakeCli(monkeypatch)
    env = environment(tmp_path, found=("claude",))

    if registered:
        assert servers(setup(env, "claude-code")) == {"claude-code": status}
    assert servers(remove(env, "claude-code")) == {"claude-code": Status.UNCHANGED}


def test_claude_removal_without_its_command(tmp_path):
    entry = {"command": NOTEWISE, "args": ["mcp"]}
    (tmp_path / ".claude.json").write_text(
        json.dumps({"mcpServers": {"notewise": entry}}), "utf-8"
    )

    changes = remove(environment(tmp_path), "claude-code")

    assert servers(changes) == {"claude-code": Status.MANUAL}


def test_batch_files_get_safe_arguments_only(tmp_path):
    client = next(c for c in CLIENTS if c.id == "codex")
    env = Environment(tmp_path, {}, {"codex": "c:/x/codex.cmd"}.get, True, mac=False)

    assert planner._cli(env, client, ["mcp", "add", "a&b"]) is None
    assert planner._cli(env, client, ["mcp", "add", "ab"]) is not None
