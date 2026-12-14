# Playlists and batches

A job is a saved checklist of videos. NoteWise runs nothing in the background: the work happens only
while you do it.

1. `open_job(source)` takes a playlist URL, or one video URL per line. It returns the `job_id` and
   item counts. Tell the user the `job_id`.
2. If there are more than 5 videos and the user has not already asked for all of them, ask whether
   to do all or a selection.
3. `get_job(job_id)` returns each item's status, `next_video_id` and `next_action`. Statuses come
   from the saved notes. Long jobs are paged: pass `next_cursor` as `cursor` to see more items.
4. For that video, run the normal workflow: `get_video`, then `get_transcript` and
   `save_note` for each missing part, then `finalize_note`.
5. Call `get_job` again and repeat until no item is pending.

Rules:

- Finish one video before starting the next.
- Skip videos that are done. Do not rewrite their saved parts.
- If one video fails (no captions, unavailable), call `mark_failed(job_id, video_id, reason)`,
  keep going with the others and list the failures with their reasons at the end.
- If the error is `blocked`, stop. More requests make a block last longer. Tell the user that the
  job can be resumed later or that transcripts can be imported.
- Fetch one transcript part at a time. Do not request translated caption tracks across a playlist.
- If you have to stop before the end, report the `job_id`, what is done and what remains.
- Do not merge videos into one document unless the user asks.
