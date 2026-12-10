# 08 - Dataflow / Apache Beam (streaming)

Status: **run once on Dataflow (streaming, 1 x e2-standard-2, ~11 minutes) and drained. Late-data update not yet shown on Dataflow.**

Measured on 2026-12-10 (12 on-time, 6 late, 4 too-late and 3 malformed test messages):

| Check | Result |
| --- | --- |
| Beam final window counts vs batch recount (`verify.sql`) | 3 of 3 company windows MATCH (6 each) |
| Dead-letter table | 4 `too_late` and 3 `malformed` rows kept with raw payload and reason |
| Valid events written | 18 (12 on-time + 6 sent after the window closed) |
| Watermark behaviour | Window closing 17:00 ET fired its ON_TIME pane at 17:03:19, about 3 minutes late |

What this run did **not** show: the 6 "late" messages were published about a minute after the window
closed, but the watermark had not passed the window yet, so Beam counted them as on time. Both panes
(ON_TIME and LATE) show a count of 6, written within a millisecond of each other. A genuine
ON_TIME-then-LATE update is shown only in the local TestStream test, not yet on Dataflow. The extra
LATE pane with an unchanged count is not explained.

Known weakness: the too-late check uses the wall clock, but the real watermark lagged about 3 minutes,
so the check can dead-letter a record that Beam itself would still have accepted.

The batch recount reads the valid-events table the same pipeline wrote, so it confirms windowing and
counting, not that nothing was lost before the pipeline.

`postings_windowed.py`: Pub/Sub -> parse/validate -> 5-minute fixed windows (2-minute allowed lateness) ->
per-company counts -> BigQuery. Malformed or too-late records go to a dead-letter table.

| Table (dataset jobs_raw) | Holds |
| --- | --- |
| `beam_windowed_counts` | One row per window pane: ON_TIME, then LATE if updated |
| `beam_events_valid` | Every record that was counted (used for the batch recomputation) |
| `beam_dead_letter` | Raw payload and reason for every record not counted |

Local tests (`pytest test_postings_windowed.py`, no cloud): routing of valid / malformed / too-late records,
and a TestStream run showing an ON_TIME pane (count 2) followed by a LATE pane (count 3).

Design note: Beam discards data past allowed lateness at the grouping step with no output. To keep those
records, they are checked before windowing against the processing-time clock, which stands in for the
watermark (the Python SDK does not expose the watermark to a DoFn). On a live stream the two are close,
but this is an approximation.
