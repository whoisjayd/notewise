# Contributing to NoteWise

Thank you for helping. This guide covers everything from a first bug report to a merged pull
request. Taking part means following the [Code of Conduct](CODE_OF_CONDUCT.md).

## Ways to help

- **Report a bug** with the [bug template](https://github.com/whoisjayd/notewise/issues/new/choose).
- **Test NoteWise with your agent** and say what worked. Client support is only claimed once tested.
- **Suggest a feature.** Open an issue before writing a large change.
- **Fix a bug or improve the docs** with a pull request.

Security problems go through the private process in [SECURITY.md](SECURITY.md), never an issue.

## Before you start

NoteWise fetches, tracks, saves and exports; the user's agent writes. Changes that conflict with
these boundaries are not accepted:

- No calls to a language model and no API keys.
- No downloading of audio or video.
- No ways around YouTube blocking.
- Local stdio only; no hosted service.

## Set up

You need Git and [uv](https://docs.astral.sh/uv/). uv installs a suitable Python (3.11 or later).

```bash
git clone https://github.com/whoisjayd/notewise
cd notewise
git switch v2
uv sync
uv run poe setup    # install the Git hooks
uv run poe check    # the Python checks CI runs
```

| Command | Does |
| --- | --- |
| `uv run poe check` | Lint, format check, types, import layers, tests with coverage |
| `uv run poe fix` | Apply safe lint fixes and format |
| `uv run poe test` | Tests with coverage |
| `uv run poe types` | Type check with ty |
| `uv run poe layers` | Check import direction |
| `uv run poe build` | Build the wheel and source distribution |
| `uv run notewise --help` | Run your working copy |

To keep test runs away from your real notes, set `NOTEWISE_HOME` and `NOTEWISE_OUTPUT_DIR` to a
temporary folder.

When trying `notewise setup`, a temporary home is not enough: it runs clients' own commands, and
some, such as `codex` on Windows, ignore `HOME`. Set their variables too (`CODEX_HOME`,
`CLAUDE_CONFIG_DIR`) or use `--dry-run`.

## How the code is organised

```text
src/notewise/
  domain/           models, errors, protocols, parsing, chunking, file names
  services/         use cases: videos, notes, exports, playlist jobs
  infrastructure/   YouTube client, note store, SQLite, settings, logging, exporters
  container.py      wires the services to infrastructure
  mcp_server/       MCP tools and error mapping
  cli/              Typer commands
  bundled_skill/    copy of the skill that ships in the wheel
plugin/             Agent Skill (the source), plugin manifests, evals
tests/              unit, packaging, live
```

Imports point inwards only: `cli` > `mcp_server` > `container` > `infrastructure` > `services` >
`domain`. `domain` and `services` stay free of I/O libraries. `uv run poe layers` enforces both.

Coding rules are in [AGENTS.md](AGENTS.md); they apply to people and agents alike.

## Tests

- Add a test with every behaviour change. For a bug, write the failing test first.
- Branch coverage must stay at 90% or above.
- Tests use fakes and recorded responses, not the network. Network tests are marked `live`:
  `uv run pytest -m live`.
- Some symlink tests are skipped on Windows without the needed privilege.

## Changing the public interface

Tool names and schemas, CLI flags, exit codes, `--json` output and on-disk formats are public.
When you change one:

1. Update the MCP tool and the CLI command together.
2. Refresh the tool snapshot: run the tests once with `UPDATE_SNAPSHOTS=1` and commit
   `tests/unit/mcp_server/tools.json`.
3. Update `plugin/skills/video-notes/`, including `references/cli.md`, and the mocks in
   `plugin/evals/`. Then copy the skill into the package:
   `UPDATE_SNAPSHOTS=1 uv run pytest tests/packaging/test_bundled_skill.py`.
4. Update the tables in the README.
5. Say in the pull request whether it breaks existing users.

## Dependencies

Add them with `uv add` and commit `uv.lock`. New releases are adopted after seven days, except
yt-dlp. Explain in the pull request why a new dependency is needed.

## Commits and pull requests

- Commit messages are a single line in [Conventional Commits](https://www.conventionalcommits.org/)
  form, such as `fix: keep saved parts on import`. A hook checks this.
- Keep one concern per pull request. The title follows the same form, because pull requests are
  squash-merged.
- Run `uv run poe check` before you push.
- Fill in the pull request template.

CI also builds the wheel and runs it on Linux, Windows and macOS, builds the website and audits
the workflows. The single check named `required` summarises them.

### AI-assisted contributions

They are welcome. Say that you used assistance, link an issue, include test output and be able to
explain every change. Read changes to workflows, release files, `AGENTS.md` and `SKILL.md` line by
line before submitting: they control what runs and what agents do.

## Releases

Maintainers only. [release-please](https://github.com/googleapis/release-please) keeps a release
pull request up to date on `main`; merging it tags the version, then
[`release.yml`](.github/workflows/release.yml) tests, builds and publishes to PyPI, the GitHub
release and the MCP Registry. Running that workflow by hand publishes to TestPyPI instead. Do not
edit version numbers by hand.

It needs trusted publishers on PyPI and TestPyPI, the `pypi` and `testpypi` environments and a
`RELEASE_PLEASE_TOKEN` secret. The 2.0 workflows have not run on GitHub yet.

## Licence

Contributions are accepted under the [Apache License 2.0](LICENSE), as section 5 of the license
describes.

## Version 1.x

The [`1.x` branch](https://github.com/whoisjayd/notewise/tree/1.x) takes fixes only. Target it
for a 1.x bug and follow the guide on that branch.
