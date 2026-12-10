# 08 - Dataflow / Apache Beam (streaming)

Status: **pipeline written and unit-tested locally. Not yet run on Dataflow.**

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
