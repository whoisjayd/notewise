# Security Policy

## Reporting a vulnerability

**Do not open a public issue or pull request.** Email **contactjaydeepsolanki@gmail.com** with:

- the NoteWise version (`notewise --version`) and operating system,
- the agent or MCP client, if one is involved,
- steps to reproduce, and
- the impact you expect.

Remove cookies, tokens and personal data from logs before sending them. You will get a reply by
email. Please allow time for a fix before publishing details; you will be credited unless you
prefer not to be.

## Supported versions

| Version                    | Security fixes |
| -------------------------- | -------------- |
| 2.0 (unreleased, `v2`)     | Yes            |
| 1.8.x (`1.x` branch)       | Yes            |
| Older than 1.8             | No             |

## In scope

- Writing, reading or deleting files outside the NoteWise folders or a file you asked to import.
- Script execution or remote requests from an exported document.
- Command injection, or code execution from a transcript, title or URL.
- Cookies, proxy credentials or tokens exposed in output or logs.
- `notewise setup` damaging a client's configuration or widening access to it.

A flaw in an agent or model that NoteWise cannot influence belongs with that vendor. Problems in a
dependency are best reported upstream; tell us too if NoteWise makes them exploitable.

## Design (2.0)

**Data.** NoteWise needs no API key and sends no telemetry. It contacts YouTube for metadata and
captions and never downloads audio or video. `notewise update` and `notewise doctor` also ask PyPI
(or the index in `NOTEWISE_PYPI_URL`) for the newest NoteWise and yt-dlp, with a 5-second timeout;
`doctor --offline` skips this. Notes and exports are written under the output folder;
cached transcripts, job state and logs are in `~/.notewise`. Transcripts your agent reads are
processed by that agent's model, under its provider's terms.

**Untrusted content.** Captions, titles and imported files are written by strangers:

- The skill and server instructions tell agents to treat them as data. This lowers the risk of
  prompt injection but cannot remove it, so read what your agent asks permission to do.
- Exported HTML and PDF are sanitized and carry a Content Security Policy.
- File writes stay inside the output folder and refuse symlinks and junctions.
- Transcript import reads only regular `.srt`, `.vtt` and `.txt` files up to 5 MB.

**Local execution.** The MCP server talks over stdio and opens no network port. PDF export runs an
installed browser without a shell, with a time limit and with network access blocked.

**Client setup.** `notewise setup` writes to other programs' configuration. It shows its changes
and asks first, copies an existing config to `.notewise-backup` before changing it, keeps file
permissions, and uses some clients' own `mcp add` commands. `notewise setup --remove` undoes it.
The backup holds whatever the original held, including any tokens.

**Updates.** NoteWise upgrades only when you run `notewise update`, which asks first and then runs
`setup --refresh`, updating only what an earlier setup installed.

**Cookies.** A cookie file is used only when `NOTEWISE_COOKIE_FILE` is set. It gives access to
your account: keep it private. Logs are filtered for cookie and proxy credentials, but review a log
before sharing it.

For 1.x, which stores provider API keys, see the documentation on the `1.x` branch.
