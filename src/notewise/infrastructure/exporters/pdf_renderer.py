"""Print HTML to PDF with an installed Chromium-based browser."""

import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from pathlib import Path
from typing import IO

from notewise.domain.errors import AppError, ErrorCode


BROWSER_ENV = "NOTEWISE_BROWSER"
_TIMEOUT_SECONDS = 20
_COMMANDS = (
    "microsoft-edge",
    "microsoft-edge-stable",
    "msedge",
    "google-chrome",
    "google-chrome-stable",
    "chrome",
    "chromium",
    "chromium-browser",
)
_WINDOWS_ROOTS = ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")
_WINDOWS_PATHS = (
    "Microsoft/Edge/Application/msedge.exe",
    "Google/Chrome/Application/chrome.exe",
    "Chromium/Application/chrome.exe",
)
_MAC_APPS = ("Microsoft Edge", "Google Chrome", "Chromium")
# The page is already inert (CSP, no remote references); these are a second barrier.
BROWSER_FLAGS = (
    "--headless=new",
    "--disable-gpu",
    "--no-first-run",
    "--no-default-browser-check",
    "--disable-extensions",
    "--disable-background-networking",
    "--disable-component-update",
    "--disable-domain-reliability",
    "--disable-sync",
    "--no-pings",
    "--proxy-server=127.0.0.1:9",
    "--proxy-bypass-list=<-loopback>",
    "--host-resolver-rules=MAP * ~NOTFOUND",
    "--no-pdf-header-footer",
    "--generate-pdf-document-outline",
)


def find_browser() -> str | None:
    """Return a browser executable. ``NOTEWISE_BROWSER`` replaces the search."""
    override = os.environ.get(BROWSER_ENV)
    if override:
        return shutil.which(override)
    for path in _install_paths():
        if path.is_file():
            return str(path)
    return next(filter(None, map(shutil.which, _COMMANDS)), None)


def _install_paths() -> Iterator[Path]:
    if sys.platform == "win32":
        for variable in _WINDOWS_ROOTS:
            if root := os.environ.get(variable):
                yield from (Path(root) / relative for relative in _WINDOWS_PATHS)
    elif sys.platform == "darwin":
        for root in (Path("/Applications"), Path.home() / "Applications"):
            for app in _MAC_APPS:
                yield root / f"{app}.app" / "Contents" / "MacOS" / app


def print_to_pdf(html: str, browser: str) -> bytes:
    """Return the PDF bytes of ``html``, or raise ``AppError``."""
    # Browser helper processes can hold profile files open for a moment on Windows.
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as directory:
        workspace = Path(directory)
        source = workspace / "document.html"
        target = workspace / "document.pdf"
        source.write_bytes(html.encode())
        run_browser(
            [
                browser,
                *BROWSER_FLAGS,
                f"--user-data-dir={workspace / 'profile'}",
                f"--print-to-pdf={target}",
                source.as_uri(),
            ]
        )
        data = target.read_bytes() if target.is_file() else b""
    if not data.startswith(b"%PDF"):
        raise failed("the browser produced no PDF")
    return data


def run_browser(
    command: list[str], *, stdout: IO[bytes] | int = subprocess.DEVNULL
) -> None:
    """Run ``command`` with a time limit; ``stdout`` may be a file to capture into."""
    try:
        # No pipes (capture into a file): a surviving child could block past the timeout.
        completed = subprocess.run(  # noqa: S603 - argument list, no shell
            command,
            stdin=subprocess.DEVNULL,
            stdout=stdout,
            stderr=subprocess.DEVNULL,
            timeout=_TIMEOUT_SECONDS,
            check=False,
        )
    except subprocess.TimeoutExpired as error:
        raise failed(f"the browser took over {_TIMEOUT_SECONDS} seconds") from error
    except OSError as error:
        raise failed(f"the browser could not start ({error.strerror})") from error
    if completed.returncode != 0:
        raise failed(f"the browser exited with code {completed.returncode}")


def failed(reason: str) -> AppError:
    """The error for a browser step that did not work."""
    return AppError(ErrorCode.EXPORT_FAILED, reason)
