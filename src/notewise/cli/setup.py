"""``notewise setup`` and ``notewise doctor``."""

from collections.abc import Sequence
from dataclasses import asdict
from typing import Annotated

import typer

from notewise.cli.output import emit, emit_error, emit_text
from notewise.domain.errors import AppError, ErrorCode
from notewise.infrastructure.client_setup.clients import CLIENTS
from notewise.infrastructure.client_setup.config_files import Status
from notewise.infrastructure.client_setup.environment import (
    Environment,
    current_environment,
)
from notewise.infrastructure.client_setup.planner import (
    Change,
    Step,
    apply_steps,
    plan_refresh,
    plan_removal,
    plan_setup,
    select_clients,
    unsupported_clients,
)


Json = Annotated[bool, typer.Option("--json", help="Print JSON.")]
_CLIENT_HELP = (
    f"Repeat for more. Default: detected. {', '.join(c.id for c in CLIENTS)}."
)
_PENDING = {Status.ADD, Status.UPDATE, Status.REMOVE}
_UNSUPPORTED = "No verified setup. Add 'notewise mcp' as a stdio MCP server yourself."


def setup(
    client: Annotated[list[str] | None, typer.Option(help=_CLIENT_HELP)] = None,
    dry_run: Annotated[bool, typer.Option(help="Only show the changes.")] = False,
    yes: Annotated[bool, typer.Option("--yes", "-y", help="Do not ask.")] = False,
    remove: Annotated[bool, typer.Option(help="Undo an earlier setup.")] = False,
    refresh: Annotated[
        bool, typer.Option(help="Only update what is already installed.")
    ] = False,
    as_json: Json = False,
) -> None:
    """Add the MCP server and the skill to your coding agents."""
    env = current_environment()
    wanted = tuple(client or ())
    try:
        steps = _plan(env, wanted, remove=remove, refresh=refresh)
    except AppError as error:
        raise typer.Exit(emit_error(error, as_json=as_json)) from error
    skipped = () if wanted or remove or refresh else _skipped(env)
    changes = tuple(step.change for step in steps)
    pending = any(change.status in _PENDING for change in changes)
    if not as_json:
        _show((*changes, *skipped))
        if not (wanted or remove or refresh):
            _show_missing(changes)
    # A JSON caller cannot answer a prompt, so it must pass --yes to apply.
    apply = pending and not dry_run and (yes or (not as_json and _confirmed()))
    if apply:
        changes = apply_steps(steps)
        if not as_json:
            emit_text("")
            _show(changes)
    if as_json:
        report = [asdict(change) for change in (*changes, *skipped)]
        emit({"applied": apply, "changes": report}, as_json=True)
    if any(change.status is Status.FAILED for change in changes):
        raise typer.Exit(1)


def doctor(
    offline: Annotated[bool, typer.Option(help="Do not look for updates.")] = False,
    as_json: Json = False,
) -> None:
    """Check the installation and say what is wrong."""
    # Imported here: ``update`` must not load what these pull in.
    from notewise.infrastructure import diagnostics  # noqa: PLC0415
    from notewise.infrastructure.settings import load_settings  # noqa: PLC0415

    checks = diagnostics.run_checks(
        current_environment(), load_settings(), online=not offline
    )
    if as_json:
        emit({"checks": [asdict(check) for check in checks]}, as_json=True)
    else:
        for check in checks:
            emit_text(f"{check.level:<5} {check.name}: {check.detail}")
    if any(check.level is diagnostics.Level.FAIL for check in checks):
        raise typer.Exit(1)


def _plan(
    env: Environment, wanted: tuple[str, ...], *, remove: bool, refresh: bool
) -> tuple[Step, ...]:
    if (remove and refresh) or (refresh and wanted):
        raise AppError(
            ErrorCode.INVALID_INPUT,
            "--refresh cannot be combined with --remove or --client.",
        )
    if refresh:
        return plan_refresh(env)
    if not remove:
        return plan_setup(env, select_clients(env, wanted))
    # Undo everywhere, including agents that have since been uninstalled.
    clients = select_clients(env, wanted) if wanted else CLIENTS
    steps = plan_removal(env, clients)
    return tuple(step for step in steps if step.change.status is not Status.UNCHANGED)


def _skipped(env: Environment) -> tuple[Change, ...]:
    return tuple(
        Change((name,), "server", "", Status.SKIPPED, _UNSUPPORTED)
        for name in unsupported_clients(env)
    )


def _confirmed() -> bool:
    return typer.confirm("Apply these changes?", err=True)


def _show(changes: Sequence[Change]) -> None:
    """Report per client; a shared skills folder appears under each."""
    if not changes:
        emit_text("Nothing to do: no supported coding agent or installed copy found.")
    names = dict.fromkeys(name for change in changes for name in change.clients)
    for name in names:
        emit_text(name)
        for change in changes:
            if name not in change.clients:
                continue
            line = f"  {change.kind:<6} {change.status:<9} {change.target}"
            emit_text(line.rstrip())
            if change.detail:
                emit_text(f"    {change.detail}")
            if change.backup:
                emit_text(f"    Backup: {change.backup}")


def _show_missing(changes: Sequence[Change]) -> None:
    found = {name for change in changes for name in change.clients}
    missing = [client.id for client in CLIENTS if client.id not in found]
    if missing:
        emit_text(f"Not installed: {', '.join(missing)}")
