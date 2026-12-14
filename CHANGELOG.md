# Changelog

## [2.0.0](https://github.com/whoisjayd/notewise/compare/v1.8.1...v2.0.0) (2026-12-14)

NoteWise 2.0 is a rewrite. Your coding agent writes the notes; NoteWise fetches transcripts, saves progress, checks the chapter and exports it. No API key is needed.

### ⚠ BREAKING CHANGES

* API-key note generation, model settings and ChatGPT or Copilot sign-in are removed.
* `notewise process` and the other 1.x commands and options are gone. Ask your agent instead.
* Standalone binaries and Docker images are no longer published. Install with `uv`.
* 1.x configuration is not read. Notes are saved to `~/NoteWise`, or `notes/` inside a project.
* NoteWise is now licensed under Apache-2.0.

See [Migrate from 1.x](https://notewise.click/docs/migrate). To stay on 1.x: `uv tool install "notewise<2"`.

### Features

**Agents**

* An MCP server with nine tools and the `video-notes` Agent Skill.
* `notewise setup` connects Claude Code, Codex, OpenCode and other agents, previews each change and can undo it.

**Notes**

* Chapters follow one checked structure: overview, ideas with self-tests, summary and key terms.
* Long videos are read in parts, saved as they are written and resumed after an interruption.
* The document is built only when every part is covered.
* Playlists work as resumable checklists, and quizzes come from the saved notes.
* Your own SRT, VTT, TXT or pasted transcripts work too.

**Export**

* Markdown, HTML, PDF and DOCX, with typeset mathematics and highlighted code.

**Command line**

* `notewise doctor` checks the installation and `notewise update` upgrades it, each with `--json`.

### Security

* Exported HTML is sanitised and carries a policy that blocks scripts and remote resources.
* File names and paths are confined to the output folder, and links inside it are refused.
* Proxy and cookie credentials are removed from logs.

### Documentation

* A new website with the documentation built in, at [notewise.click](https://notewise.click).

Releases before 2.0.0 are listed on [GitHub Releases](https://github.com/whoisjayd/notewise/releases).
