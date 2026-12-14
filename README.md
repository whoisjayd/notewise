<!-- mcp-name: io.github.whoisjayd/notewise -->

<div align="center">

<img src="website/public/logo.svg" alt="NoteWise logo" width="96">

# NoteWise

**Study notes from videos, playlists and transcripts, written by the coding agent you already use.**

[![License: Apache 2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/)
[![MCP](https://img.shields.io/badge/MCP-stdio%20server-6E56CF.svg)](https://modelcontextprotocol.io/)

[Quick start](#quick-start) ·
[Connect your agent](#connect-your-agent) ·
[Tools and commands](#tools-and-commands) ·
[Configuration](#configuration) ·
[Troubleshooting](#troubleshooting)

</div>

> [!NOTE]
> This is **2.0, in development and not yet released**. The `notewise` package on PyPI and
> [notewise.click/docs](https://notewise.click/docs) describe 1.x, which calls an LLM API itself.
> 1.x lives on the [`1.x` branch](https://github.com/whoisjayd/notewise/tree/1.x).

## Why NoteWise

A coding agent can write good notes, but it cannot reliably fetch captions, stay within tool
output limits, remember where it stopped or write files safely. NoteWise does those jobs and leaves
the writing to your agent. It needs **no model and no API key**.

- **Long videos fit.** Transcripts are split by chapter into parts small enough for one tool call.
- **Nothing is lost.** Each section is saved as soon as it is written, so work resumes after a
  crash, a timeout or a new session.
- **Coverage is checked.** A document is assembled only when every part has notes.
- **Playlists are checklists.** See what is done, what is left and what failed.
- **Timestamped headings** link back to the moment in the video.
- **Export** to HTML, PDF or DOCX.
- **Your own transcripts** work too: SRT, VTT, TXT or pasted text.

Ask your agent in plain words:

```text
Make notes from <video URL>
Turn this playlist into course notes: <playlist URL>
Take notes from lecture.srt and give me a ten-question quiz
Resume the playlist notes and export them to PDF
```

## How it works

```mermaid
sequenceDiagram
    participant A as Your agent
    participant N as NoteWise
    participant Y as YouTube
    A->>N: get_video(url)
    N->>Y: metadata and captions
    N-->>A: title, part count, saved parts
    loop every missing part
        A->>N: get_transcript(part)
        N-->>A: timestamped text
        A->>A: write notes
        A->>N: save_note(part)
    end
    A->>N: finalize_note
    N-->>A: path to the finished document
```

NoteWise has three layers. Use whichever your agent supports.

| Layer | What it is |
| --- | --- |
| [Agent Skill](plugin/skills/video-notes/SKILL.md) (`video-notes`) | The workflow and note style |
| MCP server (`notewise mcp`) | The operations as typed tools over local stdio |
| Command line (`notewise ... --json`) | The same operations for any agent with a shell |

## Quick start

You need [uv](https://docs.astral.sh/uv/getting-started/installation/) and Git.

```bash
uv tool install git+https://github.com/whoisjayd/notewise@v2
notewise setup     # connects your coding agents
notewise doctor    # checks the installation
```

Restart your agent and ask for notes. `scripts/install.sh` and `scripts/install.ps1` will do the
same from PyPI once 2.0 is released; they have not yet run on a real machine.

To see what the agent sees, read a video yourself:

```console
$ notewise video "https://www.youtube.com/watch?v=aircAruvnKk" --json
{"schema_version": 1, "video_id": "aircAruvnKk", "title": "But what is a neural network? | Deep learning chapter 1", ... "language": "en", "part_count": 12, "saved_parts": []}

$ notewise transcript aircAruvnKk --part 1
video_id: aircAruvnKk
language: en
part: 1
title: Introduction example
start: 4.22
end: 66.18
text: [0:04] This is a 3.
[0:06] It's sloppily written and rendered at an extremely low resolution of 28x28 pixels,
[0:10] but your brain has no trouble recognizing it as a 3.
...
total_parts: 12
next_part: 2
url: https://www.youtube.com/watch?v=aircAruvnKk&t=4s
```

## Connect your agent

`notewise setup` finds installed agents, shows each change and asks before making it. It copies
the `video-notes` skill and registers the MCP server. This preview is from a temporary home, shown as `~`:

```console
$ notewise setup --client codex --client cursor --dry-run
codex
  skill  add       ~/.agents/skills/video-notes
  server add       ~/.codex/config.toml
    Runs: codex mcp add notewise -- <path to notewise> mcp
    Backup: ~/.codex/config.toml.notewise-backup
cursor
  skill  add       ~/.agents/skills/video-notes
  server add       ~/.cursor/mcp.json
```

Supported targets for `--client`: `claude-code`, `codex`, `cursor`, `copilot`, `vscode`,
`opencode`, `antigravity`, `gemini`, `grok`, `qwen`, `devin`, `pi`, `droid`, `junie`, `zed`,
`cline`, `kiro`, `goose`, `amp`.

| Option | Effect |
| --- | --- |
| `--dry-run` | Only show the changes |
| `--yes` | Do not ask. With `--json`, nothing is applied without it |
| `--remove` | Undo an earlier setup. A skills folder another installed agent reads is kept |
| `--refresh` | Only update what is already installed |

Running it again reports `unchanged`. A config file that already exists is copied to
`<name>.notewise-backup` before it changes, and a skill you wrote yourself is never replaced.

> [!NOTE]
> No client has been tested end to end with 2.0 yet. Please
> [report](https://github.com/whoisjayd/notewise/issues/new/choose) what works and what does not.

### By hand

For another client, register the server yourself. The file and top-level key differ between
clients, so check yours.

```json
{
  "mcpServers": {
    "notewise": {
      "command": "notewise",
      "args": ["mcp"]
    }
  }
}
```

If the client cannot find `notewise`, use the full path from `which notewise` (macOS, Linux) or
`(Get-Command notewise).Source` (PowerShell). Then copy
[`plugin/skills/video-notes`](plugin/skills/video-notes) into the client's skills folder. Without
MCP, the skill uses the command line.

## Tools and commands

| MCP tool | Command | What it does |
| --- | --- | --- |
| `get_video` | `notewise video URL` | Details, part count and saved parts |
| `get_transcript` | `notewise transcript VIDEO_ID --part N` | One part of the transcript |
| `import_transcript` | `notewise import PATH --title TITLE` | Use your own transcript |
| `save_note` | `notewise save VIDEO_ID --file PATH [--part N]` | Save a section, document or quiz |
| `finalize_note` | `notewise finalize VIDEO_ID` | Check coverage and assemble |
| `export_note` | `notewise export VIDEO_ID --format pdf` | Export to HTML, PDF or DOCX |
| `open_job` | `notewise job open SOURCE...` | Start or resume a playlist or list |
| `get_job` | `notewise job status JOB_ID` | Video statuses and the next step |
| `mark_failed` | `notewise job fail JOB_ID VIDEO_ID --reason TEXT` | Skip a video that cannot be done |
| | `notewise setup` | Connect your coding agents |
| | `notewise doctor` | Check the installation |
| | `notewise update` | Upgrade NoteWise and yt-dlp |
| | `notewise mcp` | Run the MCP server |

The MCP `import_transcript` tool also accepts pasted text. `notewise save --file -` reads standard
input. Run `notewise COMMAND --help` for every option.

### Scripting

Add `--json` for machine-readable output with a `schema_version` field. A failure reports `code`,
`message`, `hint` and `retryable`, and exits with a fixed status:

| Exit | Code | Exit | Code |
| --- | --- | --- | --- |
| 2 | `invalid_input` | 8 | `output_exists` |
| 3 | `not_found` | 9 | `path_unsafe` |
| 4 | `no_captions` | 10 | `export_failed` |
| 5 | `blocked` | 11 | `upstream` |
| 6 | `token_required` | 12 | `state` |
| 7 | `unavailable` | | |

A usage error, such as an unknown option, also exits with 2.

## Your notes

This is a real run on the video above, with notes saved for two of its twelve parts, then
`finalize --allow-gaps` and an export to all three formats:

```text
NoteWise/
├── But what is a neural network Deep learning chapter 1.md      finished notes
├── But what is a neural network Deep learning chapter 1.html    export
├── But what is a neural network Deep learning chapter 1.pdf     export
├── But what is a neural network Deep learning chapter 1.docx    export
└── But what is a neural network Deep learning chapter 1/        one file per part
    ├── .notewise-output.json                                    which video owns the folder
    ├── 01_Introduction example.md
    └── 02_Series preview.md
```

The start of the finished document. NoteWise adds the title and the timestamped headings; the text
under them is what was saved for each part:

```markdown
# But what is a neural network? | Deep learning chapter 1

## Introduction example ([0:04](https://www.youtube.com/watch?v=aircAruvnKk&t=4s))

The task: recognize handwritten digits from a 28x28 pixel image. A person reads a sloppy "3"
without effort, but writing a program that takes the pixel grid and outputs a number is
dauntingly difficult.
```

A quiz is saved beside the notes as `<title>_quiz.md`.

The output folder is `NOTEWISE_OUTPUT_DIR` if set, else `notes/` inside the Claude Code project
(`CLAUDE_PROJECT_DIR`), else `~/NoteWise`. Saving different content over an existing section needs
an explicit overwrite. If two videos share a title, the second name carries the video id.

**PDF** is printed by an installed Edge, Chrome or Chromium. Without one you get an HTML file and a
warning; print it from your browser.

**Captions:** NoteWise uses the spoken language, preferring captions written by people over
automatic ones. Ask for another with `--language` (or the `language` argument). It selects a
caption track; the language your agent writes in is up to you.

## Configuration

Everything is optional and set with environment variables.

| Variable | Purpose | Default |
| --- | --- | --- |
| `NOTEWISE_OUTPUT_DIR` | Folder for notes and exports | see [Your notes](#your-notes) |
| `NOTEWISE_HOME` | Folder for cache, job state and logs | `~/.notewise` |
| `NOTEWISE_COOKIE_FILE` | Netscape-format cookie file for caption requests | none |
| `NOTEWISE_PROXY` | Proxy for caption requests | none |
| `NOTEWISE_BROWSER` | Browser executable for PDF export | auto-detected |
| `NOTEWISE_PYPI_URL` | Package index for `update` and `doctor` version checks | `https://pypi.org/pypi` |

In an MCP configuration, set them under the server's `env` key.

## Troubleshooting

| Problem | What to do |
| --- | --- |
| `no_captions` | Import a transcript: `notewise import file.srt --title "..."` |
| `blocked` | Wait, then retry. A cookie file or proxy may help. Or import a transcript. |
| `token_required` | Run `notewise update` so yt-dlp is current, or import a transcript. |
| `unavailable` | Check the link. Private and restricted videos need a cookie file with access. |
| `output_exists` | The content differs from what is saved. Overwrite only if you mean to. |
| Server does not start in the client | Use the full path to `notewise`; run `notewise mcp` to see errors. |
| Anything else | Run `notewise doctor`, then see `~/.notewise/logs/notewise.log`. |

`doctor` output from a temporary home, shown as `~`, with other agents' lines removed. Add
`--offline` to skip the version lookup:

```console
$ notewise doctor
ok    notewise: 2.0.0.dev0 on Python 3.13.13
ok    yt-dlp: 2026.12.12
ok    latest notewise: Up to date.
ok    latest yt-dlp: Up to date.
ok    JavaScript runtime: deno
warn  SQLite: 3.50.4 has a rare WAL corruption bug; a newer Python fixes it.
ok    PDF export: C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe
ok    home: ~/.notewise
ok    output folder: ~/NoteWise
ok    codex server: set up
ok    cursor server: set up
```

### Update and uninstall

```bash
notewise update           # asks first; --check only reports
notewise setup --remove   # take NoteWise out of your agents
uv tool uninstall notewise
```

`update` upgrades NoteWise and yt-dlp with `uv tool` or pipx, whichever installed them, then
refreshes what `setup` installed. For a pip, `uvx` or source install it prints the command for you
to run. With `--json` it applies nothing unless you pass `--yes`. On Windows it changes nothing
while a `notewise mcp` server is running, because the files are locked: close your agents first.

## Privacy and limits

- No API key and no telemetry. NoteWise contacts YouTube for metadata and captions. Only
  `notewise update` and `notewise doctor` ask PyPI for newer versions (5-second timeout;
  `doctor --offline` skips it). The MCP server never does.
- Transcripts your agent reads are processed by that agent's model, under its provider's terms.
- Audio and video are never downloaded or transcribed.
- YouTube can block caption requests. NoteWise does not work around blocks.
- YouTube's terms restrict automated access, and using cookies can put your account at risk.

Details are in the [security policy](SECURITY.md).

## Coming from 1.x

2.0 is a rewrite. Your agent writes the notes, so the API keys, model settings, binaries and Docker
image are gone. To keep the old behaviour, stay on 1.x: `uv tool install "notewise<2"`.
NoteWise 2.0 leaves your existing files in `~/.notewise` alone.

## Contributing

Bug reports, client test results and pull requests are welcome. Start with
[CONTRIBUTING.md](CONTRIBUTING.md) and the [Code of Conduct](CODE_OF_CONDUCT.md). Thanks to the
[projects NoteWise builds on](GRATITUDE.md).

## License

[Apache License 2.0](LICENSE). See [NOTICE](NOTICE).
