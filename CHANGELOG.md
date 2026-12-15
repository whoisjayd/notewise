# Changelog

## [2.1.1](https://github.com/whoisjayd/notewise/compare/v2.1.0...v2.1.1) (2026-12-15)


### Bug Fixes

* **seo:** update twitter metadata with new username ([d647fb9](https://github.com/whoisjayd/notewise/commit/d647fb9e33652ecba470441ff049acaf23fabd59))

## [2.1.0](https://github.com/whoisjayd/notewise/compare/v2.0.0...v2.1.0) (2026-12-15)


### Features

* add outline, section saving and note editing for long videos ([fe19ceb](https://github.com/whoisjayd/notewise/commit/fe19ceb47ab635e32a6718c0f6d9787df273509a))
* export Mermaid diagrams and Anki cards ([f200922](https://github.com/whoisjayd/notewise/commit/f20092229ffe807caaad6c2c41e756e301247127))
* long-video tools, note editing, Mermaid and Anki export, docs redesign ([#167](https://github.com/whoisjayd/notewise/issues/167)) ([c65bc98](https://github.com/whoisjayd/notewise/commit/c65bc98868c922088bcae408c387834f018217f4))
* parse note sections and edit finished notes ([76c8ab7](https://github.com/whoisjayd/notewise/commit/76c8ab7f03345f9c552ba044908b84d595e65e07))


### Bug Fixes

* install with Python 3.13 in the scripts ([00bec2a](https://github.com/whoisjayd/notewise/commit/00bec2a473b6034c1f657925658a2403bffd46b7))
* leave the 2.1.0 bump to release-please ([4a3c115](https://github.com/whoisjayd/notewise/commit/4a3c115d87cafa6110cd674343e1c8a183ba5f43))
* leave the 2.1.0 bump to release-please ([#169](https://github.com/whoisjayd/notewise/issues/169)) ([c34c39e](https://github.com/whoisjayd/notewise/commit/c34c39ec94437d2fe4ad3c02ebd584843dbb5d66))
* pin the skill's uvx hint to the released version ([d5d1b49](https://github.com/whoisjayd/notewise/commit/d5d1b490c6e8279a4bb3b2a28ef447fb5886ceb6))


### Documentation

* rewrite the documentation and redesign the site ([05faf48](https://github.com/whoisjayd/notewise/commit/05faf4865bb23e7177f2bc0bfb2c28325de23a18))
* rewrite the README and credit Mermaid and Humanizer ([f8b084d](https://github.com/whoisjayd/notewise/commit/f8b084d31d0293377752b8c737cd15767eea5f02))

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
