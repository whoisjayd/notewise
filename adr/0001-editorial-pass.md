# 1. Parts are the unit of coverage, not the structure of the notes

Status: accepted

## Context

A transcript is split into parts so that long videos fit in an agent's context and work can
resume after an interruption. Assembling one heading per part produced a document shaped by
YouTube chapters: repeated openings, sections a few seconds long, and titles such as
"Introduction (2)".

## Decision

Writing happens in two stages.

1. **Drafts.** The agent saves one section per part with `save_note(part=n)`. Each section
   opens with its own heading; a part with nothing of its own is saved as a comment.
   `finalize_note` refuses while parts are missing, merges footnotes and writes the assembled
   document with a `<!-- notewise:draft -->` marker.
2. **Editorial pass.** The agent reorders, merges and deduplicates that document and saves it
   whole with `save_note(overwrite=true)`, without the marker. The part sections are not
   touched, so coverage and drafts survive.

`finalize_note` rebuilds a marked draft freely but refuses to replace a document without the
marker unless `overwrite=true`.

The finished chapter follows one fixed template, defined in the skill: overview, idea sections that
each end in a self-test, summary, key terms. `domain/note_structure.py` checks the shape, not the
wording, so any language passes. The editorial save refuses a chapter that breaks it, and
`finalize_note` reports the same problems for a chapter edited in place. Drafts are not checked.

## Alternatives

- One pass in part order: cheapest, but the book keeps the video's cuts.
- A new editorial tool or stored outline: more MCP surface and state for what two existing
  calls already do.

## Consequences

- Resuming is: save the missing parts, call `finalize_note`. `output_exists` means the
  editorial pass is already done.
- A long video is edited section by section in the file, after removing the marker. A client
  without file access must send the whole document in one `save_note` call.
- A playlist job counts a video as done once its draft exists, edited or not.
