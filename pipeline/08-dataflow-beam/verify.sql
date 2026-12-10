-- 1. Final (latest-pane) windowed count per company/window from Beam vs. a batch recomputation
--    from the valid-events table the same pipeline wrote.
WITH beam_final AS (
  SELECT company_name, window_start, posting_count
  FROM `gc-job-intel.jobs_raw.beam_windowed_counts`
  QUALIFY ROW_NUMBER() OVER (PARTITION BY company_name, window_start ORDER BY pane_index DESC, written_at DESC) = 1
), batch AS (
  SELECT company_name,
         TIMESTAMP_SECONDS(300 * DIV(UNIX_SECONDS(event_ts), 300)) AS window_start,
         COUNT(*) AS posting_count
  FROM `gc-job-intel.jobs_raw.beam_events_valid`
  GROUP BY company_name, window_start
)
SELECT window_start, company_name, b.posting_count AS beam, r.posting_count AS batch_recompute,
       IF(b.posting_count = r.posting_count, 'MATCH', 'DIFFERENT') AS result
FROM beam_final b FULL OUTER JOIN batch r USING (company_name, window_start)
ORDER BY window_start, company_name;

-- 2. Dead-letter: every record that was not counted, with the reason
SELECT SPLIT(reason, ':')[OFFSET(0)] AS kind, COUNT(*) AS records
FROM `gc-job-intel.jobs_raw.beam_dead_letter` GROUP BY kind;

-- 3. Pane history: shows ON_TIME and LATE firings for the same window
SELECT window_start, company_name, pane_index, pane_timing, posting_count
FROM `gc-job-intel.jobs_raw.beam_windowed_counts` ORDER BY window_start, company_name, pane_index;
