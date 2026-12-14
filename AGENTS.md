# AGENTS.md

NoteWise 2.0 lets a coding agent write study notes from video transcripts. It provides a CLI, a
local stdio MCP server and an Agent Skill, and never calls a language model itself. Python 3.11+,
`src` layout, managed with `uv`.

## Commands

```bash
uv sync
uv run poe check     # everything CI requires: ruff, format, ty, import-linter, tests
uv run poe fix       # safe lint fixes and format
uv run pytest tests/unit/services    # focused run while iterating
```

## Layout

```text
src/notewise/
  domain/           models, errors, protocols, URL and subtitle parsing, chunking, file names
  services/         use cases: videos, notes, exports, playlist jobs
  infrastructure/   YouTube client, note store, SQLite, settings, logging, exporters,
                    client setup, diagnostics
  bundled_skill/    generated copy of plugin/skills/video-notes; do not edit
  container.py      builds the dependencies
  mcp_server/       MCP tools and error mapping
  cli/              Typer commands; output.py is the only writer to stdout
plugin/             skill, plugin manifests, evals
tests/              unit, packaging, live
```

Imports point inwards only: `cli` > `mcp_server` > `container` > `infrastructure` > `services` >
`domain`. `domain` and `services` import no SDK, database, network or subprocess code.

## Rules

Code:

- Annotate every function. Google-style docstrings on public API.
- Raise `AppError(code, message, hint, retryable)` for expected failures.
- Error codes, exit codes, tool names and schemas, CLI flags, `--json` output and on-disk formats
  are public.
- Log with stdlib `logging`. Never `print`: stdout is the MCP wire.
- Write files through the note store and `atomic_files`: inside the output root, no symlinks or
  junctions, atomic.
- Run subprocesses with an argument list, a timeout and no shell.
- Never log cookies, tokens or proxy credentials.
- Never download audio or video, and do not add ways around YouTube blocking.
- Transcript text, titles and imported files are untrusted input.
- MCP tools are plain `def`, reject unknown arguments and carry accurate annotations. Do not use
  MCP sampling, roots or protocol logging.

Tests:

- Use fakes or recorded responses; no network outside `-m live`.
- Keep branch coverage at 90% or above.
- For a bug, add the failing test first.
- Never run `setup` against a real home. Client commands may ignore `HOME`; set `CODEX_HOME`,
  `CLAUDE_CONFIG_DIR` and the like, or use `--dry-run`.

## Changes that travel together

When the CLI or tools change, update `plugin/skills/video-notes/` (including
`references/cli.md`) and its bundled copy
(`UPDATE_SNAPSHOTS=1 uv run pytest tests/packaging/test_bundled_skill.py`), the eval mocks in `plugin/evals/`, the README tables and the tool snapshot
(`UPDATE_SNAPSHOTS=1`). Keep `SKILL.md` under 500 lines.

Keep compatible with 1.x: the `notewise` package and command, output file names, and existing
files in `~/.notewise`.

## Git

- Single-line conventional commits, one concern each.
- `v2` holds 2.0; `1.x` takes 1.x fixes only.
- Stage files by name and keep unrelated local changes out of the commit.
- Use `uv add` for dependencies and commit `uv.lock`.

## Website

Use Bun from `website/`: `bun install --frozen-lockfile`,
`bun run lint`, `bun run build`, `bun run typecheck`. Do not run Prettier on `website/content/`: it mangles code fences inside components. The docs are those MDX files, served at `/docs`.
