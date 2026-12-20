-- Agreement of the model's band with each rater's label, per run. 'within_one' counts a miss of one band as close
-- (S/P or P/W); S vs W is a two-band miss. Counts are out of 30, so read them as counts, not precise percentages.
WITH bands AS (SELECT 'W' AS b, 1 AS n UNION ALL SELECT 'P', 2 UNION ALL SELECT 'S', 3)
SELECT l.rater, m.run, COUNT(*) AS pairs,
  COUNTIF(m.band = l.label) AS exact,
  COUNTIF(ABS(rm.n - rl.n) <= 1) AS within_one,
  COUNTIF(ABS(rm.n - rl.n) = 2) AS opposite,
  COUNTIF(m.parse_failed OR m.band IS NULL) AS unparsed
FROM `gc-job-intel.jobs_curated.eval_parsed` m
JOIN `gc-job-intel.jobs_curated.eval_labels` l USING (id)
LEFT JOIN bands rm ON rm.b = m.band LEFT JOIN bands rl ON rl.b = l.label
GROUP BY l.rater, m.run
UNION ALL
SELECT 'sunny vs claude (the two humans)', 0, COUNT(*), COUNTIF(a.label = b.label), NULL, NULL, NULL
FROM `gc-job-intel.jobs_curated.eval_labels` a JOIN `gc-job-intel.jobs_curated.eval_labels` b
  ON a.id = b.id AND a.rater = 'sunny' AND b.rater = 'claude'
ORDER BY 1, 2;
