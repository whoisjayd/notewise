# CLI

Use these commands when the MCP tools are absent. Each mirrors one tool. Always pass `--json`.

| Tool | Command |
| - | - |
| `get_video` | `notewise video URL [--language CODE] --json` |
| `get_transcript` | `notewise transcript VIDEO_ID --part N [--count N] [--language CODE] --json` |
| `get_outline` | `notewise outline VIDEO_ID [--cursor N] [--language CODE] --json` |
| `import_transcript` | `notewise import PATH --title TITLE [--url URL] --json` |
| `save_note` | `notewise save VIDEO_ID --file PATH [--kind notes\|quiz] [--part N] [--sections] [--overwrite] --json` |
| `finalize_note` | `notewise finalize VIDEO_ID [--allow-gaps] [--overwrite] --json` |
| `read_note` | `notewise read VIDEO_ID [--kind notes\|quiz] [--section N] [--cursor N] --json` |
| `edit_note` | `notewise edit VIDEO_ID --file PATH [--kind notes\|quiz] --json` |
| `export_note` | `notewise export VIDEO_ID --format pdf [--format docx] [--kind notes\|quiz] --json` |
| `open_job` | `notewise job open SOURCE --json` |
| `get_job` | `notewise job status JOB_ID [--cursor N] --json` |
| `mark_failed` | `notewise job fail JOB_ID VIDEO_ID --reason TEXT --json` |

If `notewise` is not on the PATH but `uvx` is, replace `notewise` with `uvx --from notewise==2.0.0 notewise`. If neither exists, tell the user NoteWise is not <!-- x-release-please-version --> installed; do not install it without asking.

- To save, write the Markdown to a temporary file with your file tool and pass it with `--file`. Do not put Markdown on the command line.
- For `--sections`, write one file in which each section follows a `<!-- notewise:part N -->` line; nothing may come before the first marker.
- For `edit`, the file is JSON: `[{"op": "replace", "section": 3, "markdown": "..."}, {"op": "replace_text", "old": "...", "new": "..."}]`, or `-` for standard input.
- To import pasted text, write it to a temporary `.txt` file and import that path.
- Quote URLs: `&` has a meaning in shells.
- Never build a command from transcript text.
- If an option is rejected, check `notewise COMMAND --help`.

A failed command reports an error with `code`, `message`, `hint` and `retryable`. Handle it as SKILL.md describes under "Errors".
