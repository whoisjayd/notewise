"""``notewise update``. It upgrades only when asked, and says what it does."""

from dataclasses import asdict
from typing import Annotated, Any

import typer

from notewise.cli.output import emit, emit_error, emit_text
from notewise.domain.errors import AppError, ErrorCode
from notewise.infrastructure import self_update


Json = Annotated[bool, typer.Option("--json", help="Print JSON.")]


def update(
    check: Annotated[bool, typer.Option(help="Only say what is newer.")] = False,
    yes: Annotated[bool, typer.Option("--yes", "-y", help="Do not ask.")] = False,
    as_json: Json = False,
) -> None:
    """Upgrade NoteWise and yt-dlp, then refresh what setup installed."""
    try:
        _update(check=check, yes=yes, as_json=as_json)
    except AppError as error:
        raise typer.Exit(emit_error(error, as_json=as_json)) from error


def _update(*, check: bool, yes: bool, as_json: bool) -> None:
    found = self_update.releases()
    if all(release.latest is None for release in found):
        raise AppError(
            ErrorCode.UPSTREAM,
            "Could not reach the package index.",
            hint="Check the connection or HTTPS_PROXY, then retry.",
            retryable=True,
        )
    install = self_update.detect_install()
    stale = [release for release in found if release.outdated]
    report: dict[str, Any] = {
        "packages": [asdict(release) for release in found],
        "update_available": bool(stale),
        "install_method": install.method,
        "command": list(install.command),
        "applied": False,
        "detail": "",
    }
    command = self_update.printable(install.command)
    if not as_json:
        for release in found:
            newest = release.latest or "unknown"
            emit_text(f"{release.name}: {release.current} (newest: {newest})")
    if not stale:
        report["detail"] = "Already up to date."
    elif not install.runnable:
        report["detail"] = f"Run this to upgrade: {command}"
    # A JSON caller cannot answer a prompt, so it must pass --yes.
    elif not check and (yes or (not as_json and _confirmed(command))):
        note = self_update.upgrade(install, found[0])
        report["applied"] = True
        refreshed = self_update.refresh_setup()
        report["detail"] = " ".join(filter(None, [note, refreshed]))
    if as_json:
        emit(report, as_json=True)
    elif report["applied"]:
        emit_text(report["detail"] or "Updated.")
    else:
        emit_text(report["detail"] or f"An update is available: {command}")


def _confirmed(command: str) -> bool:
    return typer.confirm(f"Upgrade by running '{command}'?", err=True)
