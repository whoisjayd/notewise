---
type: llm
focus: mock_calls
---

PASS if every section saved with a part number begins with a Markdown heading naming an idea, and after finalize_note the agent saved a whole document (save_note without part) or explained why not.
FAIL if a section has no heading of its own, or headings name parts, chunks or the order of the recording.
