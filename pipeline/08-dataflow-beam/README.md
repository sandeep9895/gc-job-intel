# 08 - Dataflow / Apache Beam (streaming)

Status: **run on Dataflow twice (streaming, 1 x e2-standard-2, each drained afterwards). Verified: windowed counts, late-data update and dead-letter output.**

`postings_windowed.py`: Pub/Sub -> parse/validate -> 5-minute fixed windows -> per-company counts ->
BigQuery. Malformed or too-late records go to a dead-letter table. Allowed lateness is a setting
(`--allowed_lateness`, default 120 s as in the plan); `--table_suffix` keeps test runs apart.

| Table (dataset jobs_raw) | Holds |
| --- | --- |
| `beam_windowed_counts[suffix]` | One row per window pane: ON_TIME, then LATE as late records arrive |
| `beam_events_valid[suffix]` | Every record that was counted (used for the batch recount) |
| `beam_dead_letter[suffix]` | Raw payload and reason for every record not counted |

Local tests (`pytest test_postings_windowed.py`, no cloud): routing of valid / malformed / too-late
records, and a TestStream run showing an ON_TIME pane then a LATE pane.

## Run 1 (2026-12-10, allowed lateness 120 s)

12 on-time, 6 "late", 4 too-late and 3 malformed messages.

| Check | Result |
| --- | --- |
| Beam final counts vs batch recount (`verify.sql`) | 3 of 3 company windows MATCH (6 each) |
| Dead-letter table | 4 `too_late` and 3 `malformed` rows with raw payload and reason |
| Watermark | Window closing 17:00 ET fired its ON_TIME pane at 17:03:19, about 3 minutes late |

The "late" batch was not actually late: the watermark had not passed the window yet, so it was counted
on time. Both panes showed a count of 6 written within a millisecond of each other; that extra LATE
pane with an unchanged count was not explained.

## Run 2 (2026-12-10, allowed lateness 600 s, tables `_run2`)

12 on-time messages, wait for the ON_TIME pane, then 6 messages aimed at the same window.

| Pane | Count per company | Written (UTC) |
| --- | --- | --- |
| ON_TIME (index 0) | 4 | 22:20:26 (window closed 22:20:00) |
| LATE (index 1) | 5 | 22:21:21 |
| LATE (index 2) | 6 | 22:21:21 |

Final counts matched a batch recount of `beam_events_valid_run2`: 3 of 3 MATCH (6 each). In this run
the ON_TIME pane fired 26 seconds after the window closed, so the watermark lag in run 1 (about 3
minutes) is not a fixed delay.

## Limits

- Run 2 used a 600 s allowance to make a clean late example. The plan's 120 s default is what run 1 used.
- Beam discards data past allowed lateness at the grouping step with no output, so those records are
  checked before windowing. That check uses the wall clock, not the watermark (the Python SDK does not
  expose the watermark to a DoFn). Because the watermark can lag, the check can dead-letter a record
  Beam itself would still have accepted.
- The batch recount reads the valid-events table the same pipeline wrote. It confirms windowing and
  counting, not that nothing was lost before the pipeline.
- Pub/Sub delivers at least once and this pipeline does not de-duplicate.
