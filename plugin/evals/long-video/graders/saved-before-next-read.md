---
type: tool_order
before:
  tool: mcp__plugin_notewise_notewise__save_note
  input_match: '"part"\s*:\s*1\b'
after:
  tool: mcp__plugin_notewise_notewise__get_transcript
  input_match: '"part"\s*:\s*2\b'
---
