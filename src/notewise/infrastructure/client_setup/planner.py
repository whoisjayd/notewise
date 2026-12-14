"""Work out what setup would change, then change it."""

import logging
import os
import secrets
import stat
import subprocess
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from functools import partial
from pathlib import Path

from notewise import __version__
from notewise.domain.errors import AppError, ErrorCode
from notewise.infrastructure.atomic_files import retry_locked
from notewise.infrastructure.client_setup.clients import (
    CLIENTS,
    STARTUP_SECONDS,
    UNSUPPORTED,
    Client,
    ConfigFormat,
    ServerConfig,
)
from notewise.infrastructure.client_setup.config_files import (
    Edit,
    Status,
    compare,
    edit_config,
    is_ours,
    read_entry,
    remove_from_config,
    snippet,
)
from notewise.infrastructure.client_setup.environment import Environment
from notewise.infrastructure.client_setup.skill_install import (
    SKILL_NAME,
    bundled_skill,
    inspect_removal,
    inspect_skill,
    install_skill,
    remove_skill,
)


_log = logging.getLogger(__name__)

_CLI_TIMEOUT_SECONDS = 60
_BACKUP_SUFFIX = ".notewise-backup"
# Folders uv builds for one run and may delete afterwards.
_THROWAWAY = ("archive-v", "builds-v", "environments-v")
# cmd.exe interprets these even inside an argument list given to a .cmd file.
_CMD_SPECIAL = set('&|<>^"%!')
_CHANGES = {Status.ADD, Status.UPDATE, Status.REMOVE}
_DONE = {
    Status.ADD: Status.ADDED,
    Status.UPDATE: Status.UPDATED,
    Status.REMOVE: Status.REMOVED,
}


@dataclass(frozen=True, slots=True)
class Change:
    """One item of the plan, and after applying, what happened to it."""

    clients: tuple[str, ...]
    kind: str
    target: str
    status: Status
    detail: str = ""
    # Where the file is copied before it is changed.
    backup: str = ""


Action = Callable[[], None]


@dataclass(frozen=True, slots=True)
class Step:
    """A change and how to make it."""

    change: Change
    run: Action | None = None


def server_command(env: Environment) -> tuple[str, ...]:
    """Return how clients should start the server."""
    installed = env.own or env.which("notewise")
    if installed and not is_throwaway(Path(installed)):
        return (str(Path(installed).absolute()), "mcp")
    uvx = env.which("uvx") or "uvx"
    return (uvx, "--from", f"notewise=={__version__}", "notewise", "mcp")


def is_throwaway(path: Path) -> bool:
    """Return True for a path inside an environment uv may delete."""
    return any(part.startswith(_THROWAWAY) for part in path.parts)


def select_clients(env: Environment, wanted: Sequence[str] = ()) -> tuple[Client, ...]:
    """Return the named clients, else every detected one."""
    if not wanted:
        return tuple(client for client in CLIENTS if client.detected(env))
    known = {client.id: client for client in CLIENTS}
    unknown = sorted(set(wanted) - set(known))
    if unknown:
        raise AppError(
            ErrorCode.INVALID_INPUT,
            f"Unknown client: {', '.join(unknown)}.",
            hint=f"Pass any of: {', '.join(known)}.",
        )
    return tuple(known[name] for name in dict.fromkeys(wanted))


def plan_setup(env: Environment, clients: Sequence[Client]) -> tuple[Step, ...]:
    """Return every skill copy and server registration, without changing anything."""
    command = server_command(env)
    skill = bundled_skill()
    skills = tuple(
        _skill_step(target, ids, skill)
        for target, ids in _skill_folders(env, clients).items()
    )
    servers = tuple(_server_step(env, client, command) for client in clients)
    return skills + servers


def plan_refresh(env: Environment) -> tuple[Step, ...]:
    """Return only the updates to what an earlier setup installed."""
    return tuple(
        step
        for step in plan_setup(env, select_clients(env))
        if step.change.status is Status.UPDATE
    )


def plan_removal(env: Environment, clients: Sequence[Client]) -> tuple[Step, ...]:
    """Return what taking NoteWise out of ``clients`` would change.

    A skills folder another installed client also reads is left in place.
    """
    command = server_command(env)
    selected = {client.id for client in clients}
    steps = []
    for target, ids in _skill_folders(env, clients).items():
        others = [
            client.id
            for client in CLIENTS
            if client.id not in selected
            and client.skills(env) / SKILL_NAME == target
            and client.detected(env)
        ]
        edit = inspect_removal(target)
        if others and edit.status is Status.REMOVE:
            edit = Edit(Status.KEPT, detail=f"Also used by {', '.join(others)}.")
        run = partial(remove_skill, target) if edit.status is Status.REMOVE else None
        steps.append(Step(_change(ids, "skill", target, edit), run))
    steps += [_removal_step(env, client, command) for client in clients]
    return tuple(steps)


def unsupported_clients(env: Environment) -> tuple[str, ...]:
    """Return installed agents that NoteWise cannot set up."""
    return tuple(client.id for client in UNSUPPORTED if client.detected(env))


def apply_steps(steps: Sequence[Step]) -> tuple[Change, ...]:
    """Make the planned changes. One failure does not stop the others."""
    results = []
    for step in steps:
        change = step.change
        if step.run is not None:
            try:
                step.run()
                change = replace(change, status=_DONE[change.status])
            except (OSError, subprocess.SubprocessError) as error:
                _log.warning("Setup step failed: %s", error)
                change = replace(change, status=Status.FAILED, detail=str(error))
        results.append(change)
    return tuple(results)


def _skill_folders(
    env: Environment, clients: Sequence[Client]
) -> dict[Path, tuple[str, ...]]:
    """Group clients by skills folder; several share one."""
    folders: dict[Path, tuple[str, ...]] = {}
    for client in clients:
        target = client.skills(env) / SKILL_NAME
        folders[target] = (*folders.get(target, ()), client.id)
    return folders


def _change(ids: tuple[str, ...], kind: str, target: Path, edit: Edit) -> Change:
    return Change(ids, kind, str(target), edit.status, edit.detail)


def _skill_step(target: Path, ids: tuple[str, ...], skill: dict[str, bytes]) -> Step:
    edit = inspect_skill(target, skill)
    writes = edit.status in _CHANGES
    run = partial(install_skill, target, skill) if writes else None
    return Step(_change(ids, "skill", target, edit), run)


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        return ""


def _server_step(env: Environment, client: Client, command: tuple[str, ...]) -> Step:
    config = client.server(env, command)
    try:
        if config.format is ConfigFormat.CLAUDE_CLI:
            edit, run = _claude_register(env, client, config, command)
        else:
            edit, run = _register(env, client, config, command)
    except (OSError, UnicodeDecodeError) as error:
        edit, run = Edit(Status.FAILED, detail=f"Cannot read the file: {error}"), None
    return _server_change(client, config, edit, run)


def _server_change(
    client: Client, config: ServerConfig, edit: Edit, run: Action | None
) -> Step:
    """Build a step that copies the file first, however it is then changed."""
    change = _change((client.id,), "server", config.path, edit)
    if run is None or not config.path.is_file():
        return Step(change, run)
    backup = config.path.with_name(f"{config.path.name}{_BACKUP_SUFFIX}")
    return Step(
        replace(change, backup=str(backup)),
        partial(_both, partial(_back_up, config.path, backup), run),
    )


def _removal_step(env: Environment, client: Client, command: tuple[str, ...]) -> Step:
    config = client.server(env, command)
    try:
        edit, run = _unregister(env, client, config)
    except (OSError, UnicodeDecodeError) as error:
        edit, run = Edit(Status.FAILED, detail=f"Cannot read the file: {error}"), None
    return _server_change(client, config, edit, run)


def _cli(
    env: Environment, client: Client, arguments: list[str] | None
) -> Action | None:
    """Return the client's own command, when it can safely be run."""
    if client.commands is None or arguments is None:
        return None
    executable = env.which(client.commands.program)
    if not executable:
        return None
    batch = executable.lower().endswith((".cmd", ".bat"))
    if batch and any(_CMD_SPECIAL & set(word) for word in arguments):
        return None
    return partial(_run, [executable, *arguments], env)


def _register(
    env: Environment, client: Client, config: ServerConfig, command: tuple[str, ...]
) -> tuple[Edit, Action | None]:
    """Add through the client's command when it has one, else edit the file."""
    edit = edit_config(config, _read(config.path))
    if edit.content is None:
        return edit, None
    write = partial(_write_config, config.path, edit.content)
    arguments = (
        client.commands.add(config, command)
        if client.commands and edit.status is Status.ADD
        else None
    )
    official = _cli(env, client, arguments)
    if official is None or arguments is None:
        return edit, write
    program = client.commands.program if client.commands else ""
    detail = f"Runs: {program} {' '.join(arguments)}"
    run = partial(_run_or_write, official, write, config)
    return Edit(edit.status, detail=detail), run


def _run_or_write(official: Action, write: Action, config: ServerConfig) -> None:
    try:
        official()
    except subprocess.SubprocessError as error:
        # An older release may lack the command; the documented file still works.
        _log.warning("Client command failed, editing the file: %s", error)
        write()
        return
    if config.format is ConfigFormat.TOML:
        _allow_slow_start(config)


def _allow_slow_start(config: ServerConfig) -> None:
    """Add the start-up timeout the client's command has no option for."""
    text = _read(config.path)
    entry = read_entry(config, text)
    if not isinstance(entry, dict) or "startup_timeout_sec" in entry:
        return
    header = f"[{config.keys[0]}.notewise]\n"
    content = text.replace(header, f"{header}startup_timeout_sec = {STARTUP_SECONDS}\n")
    if content != text:
        _write_config(config.path, content)


def _claude_register(
    env: Environment, client: Client, config: ServerConfig, command: tuple[str, ...]
) -> tuple[Edit, Action | None]:
    """Register through ``claude mcp add``; only read its file."""
    add = client.commands.add(config, command) if client.commands else None
    entry = read_entry(config, _read(config.path))
    status = Status.ADD if entry is None else compare(entry, config.entry)
    if status is Status.UNCHANGED:
        return Edit(status), None
    if status is Status.KEPT:
        return Edit(status, detail="Another 'notewise' server is configured."), None
    official = _cli(env, client, add)
    if official is None or add is None:
        detail = f"claude is not on PATH. Add this yourself:\n{snippet(config)}"
        return Edit(Status.MANUAL, detail=detail), None
    if status is Status.UPDATE and client.commands and client.commands.remove:
        remove = _cli(env, client, list(client.commands.remove))
        if remove is not None:
            official = partial(_both, remove, official)
    return Edit(status, detail=f"Runs: claude {' '.join(add)}"), official


def _both(first: Action, second: Action) -> None:
    first()
    second()


def _unregister(
    env: Environment, client: Client, config: ServerConfig
) -> tuple[Edit, Action | None]:
    text = _read(config.path)
    claude = config.format is ConfigFormat.CLAUDE_CLI
    if claude:
        entry = read_entry(config, text)
        if not is_ours(entry):
            return Edit(Status.UNCHANGED, detail="Not registered."), None
        edit = Edit(Status.REMOVE)
    else:
        edit = remove_from_config(config, text)
        if edit.status is not Status.REMOVE:
            return edit, None
    write = (
        None
        if edit.content is None
        else partial(_write_config, config.path, edit.content)
    )
    remove = client.commands.remove if client.commands else None
    official = _cli(env, client, list(remove) if remove else None)
    if official is None:
        if write is None:
            detail = "claude is not on PATH; remove the 'notewise' server yourself."
            return Edit(Status.MANUAL, detail=detail), None
        return Edit(Status.REMOVE), write
    if write is None:
        return Edit(Status.REMOVE), official
    return Edit(Status.REMOVE), partial(_remove_or_write, official, write, config)


def _remove_or_write(official: Action, write: Action, config: ServerConfig) -> None:
    try:
        official()
    except subprocess.SubprocessError as error:
        _log.warning("Client command failed, editing the file: %s", error)
    if is_ours(read_entry(config, _read(config.path))):
        write()


def _run(command: list[str], env: Environment) -> None:
    result = subprocess.run(  # noqa: S603 - argument list from our own table
        command,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        timeout=_CLI_TIMEOUT_SECONDS,
        env=dict(env.variables),
        check=False,
    )
    if result.returncode:
        output = (result.stderr or result.stdout).strip()[:500]
        message = f"{command[0]} exited {result.returncode}: {output}"
        raise subprocess.SubprocessError(message)


def _mode(path: Path) -> int:
    return stat.S_IMODE(path.stat().st_mode) if path.exists() else 0o600


def _back_up(path: Path, backup: Path) -> None:
    real = path.resolve()
    _replace(backup, real.read_bytes(), _mode(real))


def _write_config(path: Path, content: str) -> None:
    """Replace a config file, keeping its permissions."""
    # Write through a link: dotfile managers keep configs elsewhere.
    real = path.resolve()
    real.parent.mkdir(parents=True, exist_ok=True)
    data = content.encode()
    # Read as text, so restore the Windows line endings the file had.
    if real.is_file() and b"\r\n" in real.read_bytes():
        data = data.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
    _replace(real, data, _mode(real))


def _replace(path: Path, data: bytes, mode: int) -> None:
    """Write atomically. These files can hold tokens, so never widen access."""
    temporary = path.with_name(f".nw-{secrets.token_hex(4)}.tmp")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
    try:
        with os.fdopen(os.open(temporary, flags, mode), "wb") as handle:
            handle.write(data)
        retry_locked(lambda: temporary.replace(path))
    finally:
        temporary.unlink(missing_ok=True)
