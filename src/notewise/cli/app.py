"""The ``notewise`` command: the same operations for agents that have a shell."""

import json
import re
import sys
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Any

import typer

from notewise import __version__
from notewise.cli.output import emit, emit_error
from notewise.cli.setup import doctor, setup
from notewise.cli.update import update
from notewise.domain.errors import AppError, ErrorCode
from notewise.domain.markdown_sections import Edit
from notewise.domain.models import ExportFormat, NoteKind
from notewise.services.note_service import MAX_MARKDOWN_BYTES, Section


if TYPE_CHECKING:
    from _typeshed import DataclassInstance

    from notewise.container import Container


app = typer.Typer(
    no_args_is_help=True,
    add_completion=False,
    pretty_exceptions_enable=False,
    help="Study notes from video transcripts, written by your coding agent.",
)
job_app = typer.Typer(no_args_is_help=True, help="Playlists and batches.")
app.add_typer(job_app, name="job")


Json = Annotated[bool, typer.Option("--json", help="Print JSON.")]
VideoId = Annotated[str, typer.Argument(metavar="VIDEO_ID")]
JobId = Annotated[str, typer.Argument(metavar="JOB_ID")]
Language = Annotated[str | None, typer.Option(help="Caption language code.")]
Kind = Annotated[NoteKind, typer.Option(help="Which document.")]


def _run(
    action: Callable[["Container"], "DataclassInstance | dict[str, Any]"],
    *,
    as_json: bool,
) -> None:
    # Imported when needed: ``update`` must run without loading compiled
    # extensions, which Windows could not then replace.
    from notewise.container import build_container  # noqa: PLC0415

    try:
        emit(action(build_container()), as_json=as_json)
    except AppError as error:
        raise typer.Exit(emit_error(error, as_json=as_json)) from error


def _show_version(value: bool) -> None:
    if value:
        emit({"version": __version__}, as_json=False)
        raise typer.Exit


@app.callback()
def _root(
    version: Annotated[
        bool,
        typer.Option("--version", callback=_show_version, is_eager=True),
    ] = False,
) -> None:
    del version


@app.command()
def video(
    url: str,
    language: Language = None,
    as_json: Json = False,
) -> None:
    """Show a video's details, part count and saved parts."""
    _run(lambda c: c.videos.get_video(url, language), as_json=as_json)


@app.command()
def transcript(
    video_id: VideoId,
    part: Annotated[int, typer.Option(help="Part number.")] = 1,
    language: Language = None,
    count: Annotated[int, typer.Option(help="Parts to read in a row.")] = 1,
    as_json: Json = False,
) -> None:
    """Read one part of a transcript, or several short ones in a row."""
    _run(
        lambda c: c.videos.get_transcript(video_id, part, language, count),
        as_json=as_json,
    )


@app.command()
def outline(
    video_id: VideoId,
    cursor: Annotated[int, typer.Option(help="next_cursor of the last page.")] = 0,
    language: Language = None,
    as_json: Json = False,
) -> None:
    """List the parts with their titles, times and saved state."""
    _run(lambda c: c.videos.get_outline(video_id, cursor, language), as_json=as_json)


@app.command("import")
def import_transcript(
    path: str,
    title: Annotated[str, typer.Option(help="Title for the notes.")],
    url: Annotated[str | None, typer.Option(help="The video, if known.")] = None,
    as_json: Json = False,
) -> None:
    """Use a .srt, .vtt or .txt transcript file."""
    _run(
        lambda c: c.videos.import_transcript(title, path=path, url=url),
        as_json=as_json,
    )


@app.command()
def save(
    video_id: VideoId,
    file: Annotated[
        str, typer.Option("--file", help="Markdown file, or - for standard input.")
    ],
    kind: Kind = NoteKind.NOTES,
    part: Annotated[int | None, typer.Option(help="Transcript part covered.")] = None,
    overwrite: Annotated[bool, typer.Option(help="Replace other content.")] = False,
    sections: Annotated[
        bool,
        typer.Option(
            "--sections",
            help="The file holds several parts, each after a "
            "'<!-- notewise:part N -->' line.",
        ),
    ] = False,
    as_json: Json = False,
) -> None:
    """Save the notes for one part, several parts, or a whole document."""

    def action(container: "Container") -> "DataclassInstance":
        if not sections:
            return container.notes.save_note(
                video_id, _read_markdown(file), kind, part, overwrite
            )
        if part is not None or kind is not NoteKind.NOTES:
            raise AppError(
                ErrorCode.INVALID_INPUT,
                "--sections cannot be combined with --part or --kind.",
                hint="Put the part numbers in the file's markers.",
            )
        parts = _split_sections(_read_markdown(file))
        return container.notes.save_sections(video_id, parts, overwrite)

    _run(action, as_json=as_json)


@app.command("read")
def read_note(
    video_id: VideoId,
    kind: Kind = NoteKind.NOTES,
    section: Annotated[
        int | None, typer.Option(help="Section to read; 0 is the whole document.")
    ] = None,
    cursor: Annotated[int, typer.Option(help="next_cursor of the last page.")] = 0,
    as_json: Json = False,
) -> None:
    """List the headings of the saved document, or read one section."""
    _run(lambda c: c.edits.read_note(video_id, kind, section, cursor), as_json=as_json)


@app.command("edit")
def edit_note(
    video_id: VideoId,
    file: Annotated[
        str,
        typer.Option(
            "--file",
            help='JSON file, or - for standard input: [{"op": "replace", '
            '"section": 3, "markdown": "..."}, {"op": "replace_text", '
            '"old": "...", "new": "..."}].',
        ),
    ],
    kind: Kind = NoteKind.NOTES,
    as_json: Json = False,
) -> None:
    """Correct the saved document: replace, insert or delete sections, or text."""
    _run(
        lambda c: c.edits.edit_note(video_id, _read_edits(file), kind),
        as_json=as_json,
    )


@app.command()
def finalize(
    video_id: VideoId,
    allow_gaps: Annotated[bool, typer.Option(help="Accept missing parts.")] = False,
    overwrite: Annotated[
        bool, typer.Option(help="Rebuild over an edited document.")
    ] = False,
    as_json: Json = False,
) -> None:
    """Assemble the saved sections into the final document."""
    _run(
        lambda c: c.notes.finalize_note(video_id, allow_gaps, overwrite),
        as_json=as_json,
    )


@app.command()
def export(
    video_id: VideoId,
    formats: Annotated[
        list[ExportFormat], typer.Option("--format", help="Repeat for more.")
    ],
    kind: Kind = NoteKind.NOTES,
    as_json: Json = False,
) -> None:
    """Export a saved document."""
    _run(lambda c: c.exports.export_note(video_id, formats, kind), as_json=as_json)


@job_app.command("open")
def job_open(
    sources: Annotated[list[str], typer.Argument(metavar="SOURCE...")],
    as_json: Json = False,
) -> None:
    """Start or resume a job from a playlist URL or several video URLs."""
    _run(lambda c: c.jobs.open_job("\n".join(sources)), as_json=as_json)


@job_app.command("status")
def job_status(
    job_id: JobId,
    cursor: Annotated[int, typer.Option(help="next_cursor of the last page.")] = 0,
    as_json: Json = False,
) -> None:
    """Show each video's status and the next step."""
    _run(lambda c: c.jobs.get_job(job_id, cursor), as_json=as_json)


@job_app.command("fail")
def job_fail(
    job_id: JobId,
    video_id: VideoId,
    reason: Annotated[str, typer.Option(help="Why it cannot be done.")],
    as_json: Json = False,
) -> None:
    """Record a video that cannot be done, so the job moves on."""
    _run(lambda c: c.jobs.mark_failed(job_id, video_id, reason), as_json=as_json)


@app.command()
def mcp() -> None:
    """Run the MCP server on standard input and output."""
    # Imported here so the other commands do not pay for the SDK.
    from notewise.container import build_container  # noqa: PLC0415
    from notewise.mcp_server.server import create_server  # noqa: PLC0415

    try:
        container = build_container()
    except AppError as error:
        sys.stderr.write(f"Error ({error.code}): {error.message}\n")
        raise typer.Exit(1) from error
    create_server(container).run("stdio")


app.command()(setup)
app.command()(doctor)
app.command()(update)


def _read_markdown(source: str) -> str:
    # One byte over the limit is enough for the service to refuse it.
    limit = MAX_MARKDOWN_BYTES + 1
    try:
        if source == "-":
            data = sys.stdin.buffer.read(limit)
        else:
            with Path(source).open("rb") as handle:
                data = handle.read(limit)
        # An oversized file may be cut mid-character; the service reports its size.
        errors = "ignore" if len(data) > MAX_MARKDOWN_BYTES else "strict"
        return data.decode("utf-8-sig", errors=errors).replace("\r\n", "\n")
    except (OSError, UnicodeDecodeError) as error:
        raise AppError(
            ErrorCode.INVALID_INPUT,
            f"Cannot read the Markdown file: {error}",
            hint="Pass a UTF-8 text file with --file.",
        ) from error


def _read_edits(source: str) -> list[Edit]:
    """Read the edits from a JSON file, or standard input for ``-``."""
    try:
        return [Edit(**item) for item in json.loads(_read_markdown(source))]
    except (ValueError, TypeError) as error:
        raise AppError(
            ErrorCode.INVALID_INPUT,
            f"The edits file is not valid: {error}",
            hint='Pass a JSON list of {"op": ..., "section": ..., "markdown": ...}.',
        ) from error


_PART_MARKER = re.compile(r"[ \t]*<!--\s*notewise:part\s+(\d+)\s*-->[ \t]*")


def _split_sections(text: str) -> list[Section]:
    """Cut a file at its ``notewise:part N`` marker lines."""
    sections: list[Section] = []
    number: int | None = None
    lines: list[str] = []

    def close() -> None:
        if number is not None:
            sections.append(Section(number, "\n".join(lines).strip("\n")))
        elif "".join(lines).strip():
            raise AppError(
                ErrorCode.INVALID_INPUT,
                "Text comes before the first part marker.",
                hint="Start each section with <!-- notewise:part N -->.",
            )

    for line in text.splitlines():
        if found := _PART_MARKER.fullmatch(line):
            close()
            number, lines = int(found[1]), []
        else:
            lines.append(line)
    close()
    return sections


def main() -> None:
    """Run the command line."""
    app()
