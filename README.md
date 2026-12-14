<!-- mcp-name: io.github.whoisjayd/notewise -->

<div align="center">

<img src="https://raw.githubusercontent.com/whoisjayd/notewise/6c9932dd9bf59ccf1b9ca735fb9f380b5b11502c/website/public/logo.svg" alt="NoteWise logo" width="96">

# NoteWise

**Study chapters from videos, written by your coding agent.**

[![PyPI](https://img.shields.io/pypi/v/notewise?color=111111&label=pypi)](https://pypi.org/project/notewise/)
[![CI](https://github.com/whoisjayd/notewise/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/whoisjayd/notewise/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-111111)](https://www.python.org/)
[![MCP server](https://img.shields.io/badge/MCP-stdio%20server-111111)](https://modelcontextprotocol.io/)
[![License](https://img.shields.io/badge/license-Apache--2.0-111111)](LICENSE)

[Quick start](#quick-start) · [Sample notes](#sample-notes) · [Works with](#works-with) · [Documentation](https://notewise.click/docs) · [Contributing](#contributing)

<br>

<!-- When the launch video exists, put its GitHub user-attachments URL here, on a line of its own. -->
<a href="https://notewise.click/sample/bst-notes.pdf">
  <img src="https://raw.githubusercontent.com/whoisjayd/notewise/6c9932dd9bf59ccf1b9ca735fb9f380b5b11502c/website/public/sample/page-1.webp" alt="First page of a sample PDF: title, contents with timestamps and overview" width="48%">
  <img src="https://raw.githubusercontent.com/whoisjayd/notewise/6c9932dd9bf59ccf1b9ca735fb9f380b5b11502c/website/public/sample/page-3.webp" alt="Third page of the sample: self-test questions with answers and a tree diagram" width="48%">
</a>

<sub>Two pages of unedited output from a 19 minute lecture.</sub>

</div>

## Overview

Give your agent a video, a playlist or your own transcript. NoteWise fetches the text, splits it by chapter, saves each section as the agent writes it and builds the document only when every part is covered. The agent does the writing, so there is no API key to manage.

- **Complete.** Long videos are read part by part, and no part can be skipped.
- **Resumable.** Work survives a crash, a full context or a new session.
- **Structured.** Overview, ideas with self-tests, summary and key terms, checked before saving.
- **Traceable.** Headings link to the moment in the video they came from.
- **Portable.** Plain Markdown, with export to PDF, HTML and DOCX.
- **Local.** No telemetry. Notes and progress stay on your machine.

## Quick start

**1. Install** with [uv](https://docs.astral.sh/uv/getting-started/installation/):

```bash
uv tool install --compile-bytecode notewise
```

<details>
<summary>Or use a script that installs uv too</summary>

```bash
curl -fsSL https://notewise.click/install | sh                 # macOS, Linux
irm "https://notewise.click/install?shell=powershell" | iex    # Windows PowerShell
```

</details>

**2. Connect your agents.** NoteWise finds them, shows each change and asks first:

```bash
notewise setup
```

**3. Restart your agent and ask.**

| Say | You get |
| --- | --- |
| `Make study notes from <video URL> and give me a PDF` | A chapter and its PDF |
| `Turn this playlist into course notes` | One chapter per video, tracked as a checklist |
| `Take notes from lecture.srt` | A chapter from your own transcript |
| `Quiz me on these notes` | A multiple-choice quiz with an answer key |
| `Resume my notes` | Work continued from the last saved section |

## Sample notes

[Data structures: Binary Search Tree](https://www.youtube.com/watch?v=pYT9F8_LFTM), as NoteWise saved it:

| [Markdown](website/public/sample/bst-notes.md) | [PDF](website/public/sample/bst-notes.pdf) | [HTML](website/public/sample/bst-notes.html) | [Word](website/public/sample/bst-notes.docx) |
| :-: | :-: | :-: | :-: |
| Read it here on GitHub | 8 printable pages | One file, light and dark | Editable |

## How it works

1. **Fetch.** NoteWise gets the captions and splits them into parts small enough for one tool call.
2. **Write.** Your agent reads a part, checks facts it is unsure of and saves that section.
3. **Assemble.** Once every part is covered, the sections are joined and the chapter's shape is checked.
4. **Export.** The same notes become PDF, HTML or DOCX.

Your agent uses whichever of these it supports: the [`video-notes` skill](plugin/skills/video-notes/SKILL.md), a [local MCP server](https://notewise.click/docs/reference/mcp-tools) (`notewise mcp`) or the [command line](https://notewise.click/docs/reference/cli).

## Works with

<div align="center">
<table>
<tr>
<td align="center" width="108"><img src="https://github.com/anthropics.png?size=96" alt="" width="40" height="40"><br><sub>Claude Code</sub></td>
<td align="center" width="108"><img src="https://github.com/openai.png?size=96" alt="" width="40" height="40"><br><sub>Codex</sub></td>
<td align="center" width="108"><img src="https://github.com/anomalyco.png?size=96" alt="" width="40" height="40"><br><sub>OpenCode</sub></td>
<td align="center" width="108"><img src="https://github.com/cursor.png?size=96" alt="" width="40" height="40"><br><sub>Cursor</sub></td>
<td align="center" width="108"><img src="https://github.com/github.png?size=96" alt="" width="40" height="40"><br><sub>Copilot CLI</sub></td>
<td align="center" width="108"><img src="https://github.com/microsoft.png?size=96" alt="" width="40" height="40"><br><sub>VS Code</sub></td>
<td align="center" width="108"><img src="https://github.com/google-gemini.png?size=96" alt="" width="40" height="40"><br><sub>Gemini CLI</sub></td>
</tr>
<tr>
<td align="center" width="108"><img src="https://github.com/google-antigravity.png?size=96" alt="" width="40" height="40"><br><sub>Antigravity</sub></td>
<td align="center" width="108"><img src="https://github.com/zed-industries.png?size=96" alt="" width="40" height="40"><br><sub>Zed</sub></td>
<td align="center" width="108"><img src="https://github.com/cline.png?size=96" alt="" width="40" height="40"><br><sub>Cline</sub></td>
<td align="center" width="108"><img src="https://github.com/kirodotdev.png?size=96" alt="" width="40" height="40"><br><sub>Kiro</sub></td>
<td align="center" width="108"><img src="https://github.com/aaif-goose.png?size=96" alt="" width="40" height="40"><br><sub>Goose</sub></td>
<td align="center" width="108"><img src="https://github.com/ampcode.png?size=96" alt="" width="40" height="40"><br><sub>Amp</sub></td>
<td align="center" width="108"><img src="https://github.com/JetBrains.png?size=96" alt="" width="40" height="40"><br><sub>Junie</sub></td>
</tr>
</table>
</div>

Also set up: Devin, Droid, Grok, Qwen Code and Pi. Claude Code, Codex and OpenCode are tested end to end.

`notewise setup` previews every change, backs up existing config files and never replaces a skill you wrote. `--client codex` limits it to one agent and `--remove` undoes it. [Settings locations](https://notewise.click/docs/agents#supported) · [Manual setup](https://notewise.click/docs/agents#by-hand)

## Documentation

| Guide | What it answers |
| --- | --- |
| [Notes](https://notewise.click/docs/use/notes) | What a chapter contains, how to change its style, how to resume |
| [Playlists](https://notewise.click/docs/use/playlists) | How to turn a whole course into notes, one video at a time |
| [Your own transcripts](https://notewise.click/docs/use/transcripts) | Which SRT, VTT, TXT and pasted text works |
| [Quizzes](https://notewise.click/docs/use/quizzes) | How to test yourself on the notes |
| [Export](https://notewise.click/docs/use/export) | PDF, HTML and DOCX, and what each keeps |
| [CLI](https://notewise.click/docs/reference/cli) and [MCP tools](https://notewise.click/docs/reference/mcp-tools) | Every command, tool, option and result |
| [Configuration](https://notewise.click/docs/reference/configuration) and [files](https://notewise.click/docs/reference/files) | Settings, and where notes and state are stored |
| [Troubleshooting](https://notewise.click/docs/troubleshooting) and [error codes](https://notewise.click/docs/reference/errors) | What went wrong and what to do |
| [Moving from 1.x](https://notewise.click/docs/migrate) | What changed in 2.0 and what happens to old data |

## Privacy

No API key and no telemetry. NoteWise downloads captions, never audio or video. What your agent reads goes to its model provider. [Details and limits](https://notewise.click/docs/reference/privacy).

## Contributing

Bug reports, client test results and pull requests are welcome.

```bash
git clone https://github.com/whoisjayd/notewise && cd notewise
uv sync
uv run poe check   # lint, types, import layers and tests, as CI runs them
```

[CONTRIBUTING.md](CONTRIBUTING.md) explains the layout, the checks and how to test a client. Everyone taking part follows the [Code of Conduct](CODE_OF_CONDUCT.md).

## Support

| You want to | Go to |
| --- | --- |
| Fix a problem | Run `notewise doctor`, then see [troubleshooting](https://notewise.click/docs/troubleshooting) |
| Report a bug | [Open a bug report](https://github.com/whoisjayd/notewise/issues/new?template=bug_report.yml) |
| Suggest a feature | [Open a feature request](https://github.com/whoisjayd/notewise/issues/new?template=feature_request.yml) |
| Report a vulnerability | Privately, as the [security policy](SECURITY.md) describes |
| See what changed | [Releases](https://github.com/whoisjayd/notewise/releases) |

## Acknowledgements

NoteWise is built on [yt-dlp](https://github.com/yt-dlp/yt-dlp) and [youtube-transcript-api](https://github.com/jdepoix/youtube-transcript-api) for captions, the [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk) for the server, [Typer](https://github.com/fastapi/typer) for the command line, and [markdown-it-py](https://github.com/executablebooks/markdown-it-py), [python-docx](https://github.com/python-openxml/python-docx) and [latex2mathml](https://github.com/roniemartinez/latex2mathml) for exports. It is developed with [uv](https://github.com/astral-sh/uv), [Ruff](https://github.com/astral-sh/ruff) and [ty](https://github.com/astral-sh/ty). [Full list](GRATITUDE.md).

## License

NoteWise is licensed under the [Apache License 2.0](LICENSE); see [NOTICE](NOTICE). Contributions are accepted under the same license.

<div align="center">
<br>

[Website](https://notewise.click) · [Documentation](https://notewise.click/docs) · [PyPI](https://pypi.org/project/notewise/) · [Releases](https://github.com/whoisjayd/notewise/releases)

<sub>Made by <a href="https://github.com/whoisjayd">Jaydeep Solanki</a></sub>

<a href="#quick-start">Back to quick start</a>

</div>
