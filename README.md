<!-- mcp-name: io.github.whoisjayd/notewise -->

<p align="center">
  <a href="https://notewise.click">
    <img src="https://raw.githubusercontent.com/whoisjayd/notewise/main/website/public/logo.svg" alt="NoteWise" width="88">
  </a>
</p>

<h1 align="center">NoteWise</h1>

<p align="center">Turn a video into study notes. Your coding agent writes them, and NoteWise makes sure nothing is skipped.</p>

<p align="center">
  <a href="https://pypi.org/project/notewise/"><img alt="PyPI" src="https://img.shields.io/pypi/v/notewise?style=flat-square&color=111111&label=pypi"></a>
  <a href="https://github.com/whoisjayd/notewise/actions/workflows/ci.yml"><img alt="CI" src="https://img.shields.io/github/actions/workflow/status/whoisjayd/notewise/ci.yml?style=flat-square&branch=main&label=ci"></a>
  <a href="https://www.python.org/"><img alt="Python 3.11+" src="https://img.shields.io/badge/python-3.11%2B-111111?style=flat-square"></a>
  <a href="LICENSE"><img alt="License" src="https://img.shields.io/badge/license-Apache--2.0-111111?style=flat-square"></a>
</p>

<p align="center">
  <a href="#install">Install</a> ·
  <a href="#what-it-looks-like">Example</a> ·
  <a href="#works-with">Agents</a> ·
  <a href="#faq">FAQ</a> ·
  <a href="https://notewise.click/docs">Docs</a>
</p>

<p align="center">
  <a href="https://notewise.click/sample/bst-notes.pdf">
    <img src="https://raw.githubusercontent.com/whoisjayd/notewise/main/website/public/sample/page-1.webp" alt="First page of a sample PDF: title, contents with timestamps and overview" width="46%">
    <img src="https://raw.githubusercontent.com/whoisjayd/notewise/main/website/public/sample/page-3.webp" alt="Third page of the sample: self-test questions with answers and a tree diagram" width="46%">
  </a>
  <br>
  <sub>Unedited notes from a 19 minute lecture. <a href="https://notewise.click/sample/bst-notes.pdf">Open the PDF</a>.</sub>
</p>

## Why NoteWise exists

Coding agents already read, reason and write well. They are bad at the mechanical parts of turning a video into notes:

- They cannot reliably fetch captions, and a long transcript does not fit one tool call.
- Given two hours of lecture, they write confidently about the first stretch and drift past the rest, and you will not notice.
- Nothing is saved as they go, so a crashed session or a full context loses the work.
- They have no way to check that every part of the video was covered.

Most tools solve this by calling a language model themselves, which means another API key, another bill and another set of settings. NoteWise did that in 1.x. In 2.0 it stopped. **Your agent writes the notes, and NoteWise does everything a model cannot do reliably.**

| Your agent | NoteWise |
| --- | --- |
| Reads each part and writes its section | Fetches the captions and splits them by chapter |
| Checks facts it is unsure of | Saves every section the moment it is written |
| Writes quizzes when you ask | Refuses to build the chapter until every part has a section |
| | Links each heading to its moment in the video, tracks playlists, exports PDF, HTML and Word |

The result is a study chapter you can trust to cover the whole video, that survives interruptions, and that costs you nothing beyond the agent you already use.

- Works from YouTube captions, a playlist, or your own `.srt`, `.vtt` or `.txt` file.
- Output is plain Markdown on your disk.
- No API key, no telemetry, nothing uploaded except what your agent already sends to its model.

## Install

```bash
uv tool install --python 3.13 --compile-bytecode notewise
notewise setup
```

`notewise setup` finds the agents on your machine, shows each change it would make and asks before writing. Restart your agent afterwards.

NoteWise needs Python 3.11 or newer. `--python 3.13` makes [uv](https://docs.astral.sh/uv/getting-started/installation/) download one if you have none. Without uv, this installs uv first:

```bash
curl -fsSL https://notewise.click/install | sh                 # macOS, Linux
irm "https://notewise.click/install?shell=powershell" | iex    # Windows PowerShell
```

## What it looks like

You ask your agent:

```text
Make study notes from https://www.youtube.com/watch?v=pYT9F8_LFTM and give me a PDF
```

Behind that, the agent calls [NoteWise's twelve tools](https://notewise.click/docs/reference/mcp-tools). The same steps from a shell:

```console
$ notewise video https://www.youtube.com/watch?v=pYT9F8_LFTM
title: Data structures: Binary Search Tree
duration: 1167.0
part_count: 6
saved_parts: []

$ notewise save pYT9F8_LFTM --part 4 --file part4.md
video_id: pYT9F8_LFTM
kind: notes
part: 4
missing_parts: [5, 6]

$ notewise finalize pYT9F8_LFTM
Error (invalid_input): Parts without a section: 5, 6.
Save them with save_note (notewise save), or allow gaps (allow_gaps in MCP, --allow-gaps in the CLI).
```

That last error is the point. The agent has to go back and write parts 5 and 6, and only then does the chapter get built.

Other things to ask for:

| Say | You get |
| --- | --- |
| `Turn this playlist into course notes` | One chapter per video, tracked as a checklist |
| `Take notes from lecture.srt` | A chapter from your own transcript |
| `Quiz me on these notes` | A multiple-choice quiz with an answer key |
| `Export the notes as PDF and Word` | Files beside the Markdown |
| `Resume my notes` | Work continued from the last saved section |
| `Read the notes back and fix section 3` | A check and correction of the finished file, one section at a time |
| `Write notes for this 3 hour lecture` | Parts of about 14,000 bytes, so nothing is skipped; works without chapters too |

Notes go to `~/NoteWise`, or to `notes/` in your project with Claude Code. Samples: [Markdown](website/public/sample/bst-notes.md), [PDF](website/public/sample/bst-notes.pdf), [HTML](website/public/sample/bst-notes.html), [Word](website/public/sample/bst-notes.docx).

PDF export prints through Chrome, Edge or Chromium, so one of them must be installed. Without one you get the HTML and a warning.

## Works with

<table align="center">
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

Devin, Droid, Grok, Qwen Code and Pi are set up too. Claude Code, Codex and OpenCode are tested end to end. An agent uses the [`video-notes` skill](plugin/skills/video-notes/SKILL.md), the [MCP server](https://notewise.click/docs/reference/mcp-tools) (`notewise mcp`) or the [command line](https://notewise.click/docs/reference/cli), whichever it supports.

`notewise setup` backs up config files it changes and never replaces a skill you wrote. `--client codex` limits it to one agent and `--remove` undoes everything. [Settings locations](https://notewise.click/docs/reference/clients#supported-agents) · [Set up by hand](https://notewise.click/docs/agents#set-up-an-agent-by-hand)

## FAQ

<details>
<summary><b>Does it need an API key?</b></summary>

No. NoteWise never calls a language model. Your agent already has one.

</details>

<details>
<summary><b>What leaves my machine?</b></summary>

Caption requests go to YouTube. Transcript text and your notes go to your agent and its model provider. NoteWise sends no telemetry, downloads no audio or video, and keeps notes and progress on your disk. See [Privacy](https://notewise.click/docs/reference/privacy).

</details>

<details>
<summary><b>The video has no captions, or YouTube blocks the request.</b></summary>

Save the transcript as `.srt`, `.vtt` or `.txt` and give the file to your agent. See [Your own transcripts](https://notewise.click/docs/use/transcripts).

</details>

<details>
<summary><b>Can I finish with some parts missing?</b></summary>

Yes. Ask for an incomplete document and the result lists what is missing.

</details>

<details>
<summary><b>Why did PDF export give me an HTML file?</b></summary>

PDF is printed by Chrome, Edge or Chromium. If none is installed you get the HTML and a warning. Set `NOTEWISE_BROWSER` to choose a browser.

</details>

<details>
<summary><b>Something is wrong.</b></summary>

Run `notewise doctor`, then see [Troubleshooting](https://notewise.click/docs/troubleshooting).

</details>

<details>
<summary><b>I used 1.x.</b></summary>

2.0 is a rewrite. See [Moving from 1.x](https://notewise.click/docs/migrate) for what changed and what happens to old data.

</details>

## Documentation

[Notes](https://notewise.click/docs/use/notes) · [Playlists](https://notewise.click/docs/use/playlists) · [Transcripts](https://notewise.click/docs/use/transcripts) · [Quizzes](https://notewise.click/docs/use/quizzes) · [Export](https://notewise.click/docs/use/export) · [CLI](https://notewise.click/docs/reference/cli) · [MCP tools](https://notewise.click/docs/reference/mcp-tools) · [Configuration](https://notewise.click/docs/reference/configuration) · [Error codes](https://notewise.click/docs/reference/errors)

## Contributing

Bug reports, client test results and pull requests are welcome. [CONTRIBUTING.md](CONTRIBUTING.md) covers the layout, the checks and how to test a client.

```bash
git clone https://github.com/whoisjayd/notewise && cd notewise
uv sync
uv run poe check   # lint, types, import layers and tests, as CI runs them
```

[Report a bug](https://github.com/whoisjayd/notewise/issues/new?template=bug_report.yml) · [Request a feature](https://github.com/whoisjayd/notewise/issues/new?template=feature_request.yml) · [Report a vulnerability](SECURITY.md) · [Releases](https://github.com/whoisjayd/notewise/releases)

## Acknowledgements

NoteWise stands on open-source work. The main pieces:

| | |
| --- | --- |
| **Captions** | [yt-dlp](https://github.com/yt-dlp/yt-dlp), [youtube-transcript-api](https://github.com/jdepoix/youtube-transcript-api) |
| **Server and CLI** | [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk), [Typer](https://github.com/fastapi/typer), [Pydantic](https://github.com/pydantic/pydantic) |
| **Exports** | [markdown-it-py](https://github.com/executablebooks/markdown-it-py), [python-docx](https://github.com/python-openxml/python-docx), [latex2mathml](https://github.com/roniemartinez/latex2mathml), [Pygments](https://pygments.org/), [nh3](https://github.com/messense/nh3) |
| **Tooling** | [uv](https://github.com/astral-sh/uv), [Ruff](https://github.com/astral-sh/ruff), [ty](https://github.com/astral-sh/ty), [pytest](https://github.com/pytest-dev/pytest) |

The complete list is in [GRATITUDE.md](GRATITUDE.md).

## License

NoteWise is released under the [Apache License 2.0](LICENSE). See [NOTICE](NOTICE) for attributions.

Contributions are accepted under the same license, and everyone taking part follows the [Code of Conduct](CODE_OF_CONDUCT.md).

---

<p align="center">
  <a href="https://notewise.click">Website</a> ·
  <a href="https://notewise.click/docs">Documentation</a> ·
  <a href="https://pypi.org/project/notewise/">PyPI</a> ·
  <a href="https://github.com/whoisjayd/notewise/releases">Releases</a>
  <br><br>
  <sub>Made by <a href="https://github.com/whoisjayd">Jaydeep Solanki</a></sub>
</p>
