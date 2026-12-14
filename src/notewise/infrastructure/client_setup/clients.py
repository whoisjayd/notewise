"""The supported agents and where each keeps its skills and MCP servers.

Every path, format and command here comes from that client's documentation or its
``--help``. Do not add a client, or change one, without checking it there.
"""

import json
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any

from notewise.infrastructure.client_setup.environment import Environment


SERVER_NAME = "notewise"
# The first start through uvx downloads packages; a short default would fail it.
STARTUP_SECONDS = 60


class ConfigFormat(StrEnum):
    """How a client's server list is written."""

    JSON = "json"
    TOML = "toml"
    GOOSE_YAML = "goose-yaml"
    # ~/.claude.json is busy and large, so only Claude Code's own command edits it.
    CLAUDE_CLI = "claude-cli"


@dataclass(frozen=True, slots=True)
class ServerConfig:
    """Where one server entry goes and what it looks like."""

    format: ConfigFormat
    path: Path
    keys: tuple[str, ...]
    entry: dict[str, Any]


Resolver = Callable[[Environment, tuple[str, ...]], ServerConfig]
Location = Callable[[Environment], Path]
AddArguments = Callable[[ServerConfig, tuple[str, ...]], list[str] | None]


@dataclass(frozen=True, slots=True)
class Commands:
    """The client's own commands for managing MCP servers."""

    program: str
    add: AddArguments
    remove: tuple[str, ...] | None = None


@dataclass(frozen=True, slots=True)
class Client:
    """One coding agent."""

    id: str
    executables: tuple[str, ...]
    markers: Callable[[Environment], tuple[Path, ...]]
    skills: Location
    server: Resolver
    commands: Commands | None = None

    def detected(self, env: Environment) -> bool:
        """Return True when the client looks installed."""
        return any(env.which(name) for name in self.executables) or any(
            path.exists() for path in self.markers(env)
        )


@dataclass(frozen=True, slots=True)
class Unsupported:
    """An agent that is recognised but has no verified way to be set up."""

    id: str
    executables: tuple[str, ...]
    markers: tuple[tuple[str, ...], ...]

    def detected(self, env: Environment) -> bool:
        """Return True when the client looks installed."""
        return any(env.which(name) for name in self.executables) or any(
            env.home.joinpath(*parts).exists() for parts in self.markers
        )


def _agents_skills(env: Environment) -> Path:
    """Return the cross-client skills folder."""
    return env.home / ".agents" / "skills"


def _plain(command: tuple[str, ...]) -> dict[str, Any]:
    return {"command": command[0], "args": list(command[1:])}


def _json(
    path: Location,
    *,
    keys: tuple[str, ...] = ("mcpServers",),
    extra: dict[str, Any] | None = None,
) -> Resolver:
    def resolve(env: Environment, command: tuple[str, ...]) -> ServerConfig:
        entry = {**(extra or {}), **_plain(command)}
        return ServerConfig(ConfigFormat.JSON, path(env), keys, entry)

    return resolve


def _toml(path: Location) -> Resolver:
    def resolve(env: Environment, command: tuple[str, ...]) -> ServerConfig:
        entry = {**_plain(command), "startup_timeout_sec": STARTUP_SECONDS}
        return ServerConfig(ConfigFormat.TOML, path(env), ("mcp_servers",), entry)

    return resolve


def _add(*options: str, separator: bool = True) -> AddArguments:
    """Build ``mcp add [options] notewise [--] command args``."""

    def arguments(config: ServerConfig, command: tuple[str, ...]) -> list[str] | None:
        del config
        if separator:
            return ["mcp", "add", *options, SERVER_NAME, "--", *command]
        # Without "--" the client would read the server's options as its own.
        if any(word.startswith("-") for word in command):
            return None
        return ["mcp", "add", *options, SERVER_NAME, *command]

    return arguments


def _claude_home(env: Environment) -> Path:
    return env.directory("CLAUDE_CONFIG_DIR", ".claude")


def _claude_server(env: Environment, command: tuple[str, ...]) -> ServerConfig:
    path = env.directory("CLAUDE_CONFIG_DIR") / ".claude.json"
    return ServerConfig(ConfigFormat.CLAUDE_CLI, path, ("mcpServers",), _plain(command))


def _config_home(env: Environment) -> Path:
    return env.directory("XDG_CONFIG_HOME", ".config")


def _app_data(env: Environment) -> Path:
    """Return where desktop applications keep per-user settings."""
    if env.windows:
        return env.directory("APPDATA", "AppData", "Roaming")
    if env.mac:
        return env.home / "Library" / "Application Support"
    return _config_home(env)


def _jsonc_or_json(folder: Path, stem: str) -> Path:
    """Prefer the ``.jsonc`` file when that is the one the user has."""
    commented = folder / f"{stem}.jsonc"
    return commented if commented.is_file() else folder / f"{stem}.json"


def _opencode_server(env: Environment, command: tuple[str, ...]) -> ServerConfig:
    path = _jsonc_or_json(_config_home(env) / "opencode", "opencode")
    entry: dict[str, Any] = {"type": "local", "command": list(command)}
    # 2.x nests servers under "servers" and still reads the 1.x shape.
    if _mentions(path, '"servers"'):
        return ServerConfig(ConfigFormat.JSON, path, ("mcp", "servers"), entry)
    return ServerConfig(ConfigFormat.JSON, path, ("mcp",), {**entry, "enabled": True})


def _opencode_add(config: ServerConfig, command: tuple[str, ...]) -> list[str] | None:
    # Only 2.x has this command, and only a 2.x config proves which is installed.
    if config.keys != ("mcp", "servers"):
        return None
    return ["mcp", "add", "--global", SERVER_NAME, "--", *command]


def _mentions(path: Path, needle: str) -> bool:
    """Search the text, so a commented ``.jsonc`` file is still understood."""
    try:
        return needle in path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError):
        return False


def _vscode_config(env: Environment) -> Path:
    return _app_data(env) / "Code" / "User" / "mcp.json"


def _vscode_add(config: ServerConfig, command: tuple[str, ...]) -> list[str]:
    del command
    return ["--add-mcp", json.dumps({"name": SERVER_NAME, **config.entry})]


def _zed_config(env: Environment) -> Path:
    folder = _app_data(env) / "Zed" if env.windows else _config_home(env) / "zed"
    return folder / "settings.json"


def _goose_config(env: Environment) -> Path:
    if env.windows:
        return _app_data(env) / "Block" / "goose" / "config" / "config.yaml"
    return _config_home(env) / "goose" / "config.yaml"


def _goose_server(env: Environment, command: tuple[str, ...]) -> ServerConfig:
    entry = {
        "type": "stdio",
        "name": SERVER_NAME,
        "enabled": True,
        "cmd": command[0],
        "args": list(command[1:]),
        "timeout": 300,
    }
    path = _goose_config(env)
    return ServerConfig(ConfigFormat.GOOSE_YAML, path, ("extensions",), entry)


def _codex_home(env: Environment) -> Path:
    return env.directory("CODEX_HOME", ".codex")


def _copilot_home(env: Environment) -> Path:
    return env.directory("COPILOT_HOME", ".copilot")


def _copilot_skills(env: Environment) -> Path:
    # VS Code's Copilot reads only this folder; the Copilot CLI reads it too.
    return _copilot_home(env) / "skills"


def _kiro_home(env: Environment) -> Path:
    return env.directory("KIRO_HOME", ".kiro")


def _cline_settings(env: Environment) -> Path:
    default = (".cline", "data", "settings", "cline_mcp_settings.json")
    return env.directory("CLINE_MCP_SETTINGS_PATH", *default)


def _devin_config(env: Environment) -> Path:
    folder = _app_data(env) if env.windows else _config_home(env)
    return folder / "devin" / "mcp_config.json"


def _gemini(env: Environment, *parts: str) -> Path:
    return env.home.joinpath(".gemini", *parts)


def _amp_home(env: Environment) -> Path:
    return env.home / ".config" / "amp"


def _home(*parts: str) -> Location:
    return lambda env: env.home.joinpath(*parts)


def _markers(*locations: Location) -> Callable[[Environment], tuple[Path, ...]]:
    return lambda env: tuple(location(env) for location in locations)


CLIENTS = (
    Client(
        "claude-code",
        ("claude",),
        _markers(_claude_home),
        lambda env: _claude_home(env) / "skills",
        _claude_server,
        Commands(
            "claude",
            _add("--scope", "user"),
            ("mcp", "remove", "--scope", "user", SERVER_NAME),
        ),
    ),
    Client(
        "codex",
        ("codex",),
        _markers(_codex_home),
        _agents_skills,
        _toml(lambda env: _codex_home(env) / "config.toml"),
        Commands("codex", _add(), ("mcp", "remove", SERVER_NAME)),
    ),
    Client(
        "cursor",
        ("cursor-agent", "cursor"),
        _markers(_home(".cursor")),
        _agents_skills,
        _json(_home(".cursor", "mcp.json"), extra={"type": "stdio"}),
    ),
    Client(
        "copilot",
        ("copilot",),
        _markers(_copilot_home),
        _copilot_skills,
        _json(
            lambda env: _copilot_home(env) / "mcp-config.json",
            extra={"type": "local", "tools": ["*"]},
        ),
        Commands("copilot", _add(), ("mcp", "remove", SERVER_NAME)),
    ),
    Client(
        "vscode",
        ("code",),
        _markers(lambda env: _vscode_config(env).parent),
        _copilot_skills,
        _json(_vscode_config, keys=("servers",), extra={"type": "stdio"}),
        Commands("code", _vscode_add),
    ),
    Client(
        "opencode",
        ("opencode",),
        _markers(lambda env: _config_home(env) / "opencode"),
        _agents_skills,
        _opencode_server,
        Commands("opencode", _opencode_add),
    ),
    Client(
        "antigravity",
        ("agy", "antigravity"),
        lambda env: (
            _gemini(env, "antigravity"),
            _gemini(env, "antigravity-cli"),
            _gemini(env, "config", "mcp_config.json"),
        ),
        _agents_skills,
        _json(lambda env: _gemini(env, "config", "mcp_config.json")),
        Commands("agy", _add(separator=False), ("mcp", "remove", SERVER_NAME)),
    ),
    Client(
        "gemini",
        ("gemini",),
        _markers(lambda env: _gemini(env, "settings.json")),
        _agents_skills,
        _json(lambda env: _gemini(env, "settings.json")),
        Commands(
            "gemini",
            _add("--scope", "user", separator=False),
            ("mcp", "remove", "--scope", "user", SERVER_NAME),
        ),
    ),
    Client(
        "grok",
        ("grok",),
        _markers(_home(".grok")),
        _agents_skills,
        _toml(_home(".grok", "config.toml")),
        Commands("grok", _add()),
    ),
    Client(
        "qwen",
        ("qwen",),
        _markers(_home(".qwen")),
        _agents_skills,
        _json(_home(".qwen", "settings.json")),
        Commands(
            "qwen",
            _add("--scope", "user", separator=False),
            ("mcp", "remove", SERVER_NAME),
        ),
    ),
    Client(
        "devin",
        ("devin",),
        _markers(lambda env: _devin_config(env).parent),
        _agents_skills,
        _json(_devin_config),
        Commands("devin", _add("-s", "user")),
    ),
    Client(
        "pi",
        (),
        _markers(_home(".pi", "agent")),
        _agents_skills,
        _json(_home(".pi", "agent", "mcp.json")),
        Commands("pi", _add()),
    ),
    Client(
        "droid",
        ("droid",),
        _markers(_home(".factory")),
        _agents_skills,
        _json(_home(".factory", "mcp.json"), extra={"type": "stdio"}),
    ),
    Client(
        "junie",
        ("junie",),
        _markers(_home(".junie")),
        _agents_skills,
        _json(_home(".junie", "mcp", "mcp.json")),
    ),
    Client(
        "zed",
        ("zed",),
        _markers(lambda env: _zed_config(env).parent),
        _agents_skills,
        _json(_zed_config, keys=("context_servers",), extra={"env": {}}),
    ),
    Client(
        "cline",
        ("cline",),
        _markers(_home(".cline")),
        _home(".cline", "skills"),
        _json(_cline_settings),
    ),
    Client(
        "kiro",
        ("kiro-cli", "kiro"),
        _markers(_kiro_home),
        lambda env: _kiro_home(env) / "skills",
        _json(lambda env: _kiro_home(env) / "settings" / "mcp.json"),
    ),
    Client(
        "goose",
        ("goose",),
        _markers(_goose_config),
        _agents_skills,
        _goose_server,
    ),
    Client(
        "amp",
        ("amp",),
        _markers(_amp_home),
        _agents_skills,
        _json(
            lambda env: _jsonc_or_json(_amp_home(env), "settings"),
            keys=("amp.mcpServers",),
        ),
    ),
)

UNSUPPORTED = (
    Unsupported("crush", ("crush",), ((".config", "crush"),)),
    Unsupported("warp", ("warp", "oz"), ((".warp",),)),
    Unsupported("windsurf", ("windsurf",), ((".codeium", "windsurf"),)),
    Unsupported("kilo", ("kilo", "kilocode"), ((".config", "kilo"), (".kilocode",))),
    Unsupported("continue", ("cn",), ((".continue",),)),
    Unsupported("kimi", ("kimi",), ((".kimi",),)),
    Unsupported("vibe", ("vibe",), ((".vibe",),)),
    Unsupported("openhands", ("openhands",), ((".openhands",),)),
)
