-- Confusion matrix against Sunny's labels (run 1), then run-to-run consistency of the model itself.
SELECT 'confusion (rows = Sunny label, cols = model band, run 1)' AS section, l.label AS human, m.band AS model, COUNT(*) AS pairs
FROM `gc-job-intel.jobs_curated.eval_parsed` m
JOIN `gc-job-intel.jobs_curated.eval_labels` l USING (id)
WHERE l.rater = 'sunny' AND m.run = 1
GROUP BY human, model
UNION ALL
SELECT 'consistency (same band in run 1 and run 2)', NULL, NULL,
  COUNTIF(a.band = b.band) FROM `gc-job-intel.jobs_curated.eval_parsed` a
  JOIN `gc-job-intel.jobs_curated.eval_parsed` b ON a.id = b.id AND a.run = 1 AND b.run = 2
UNION ALL
SELECT 'consistency (score identical in both runs)', NULL, NULL,
  COUNTIF(a.score = b.score) FROM `gc-job-intel.jobs_curated.eval_parsed` a
  JOIN `gc-job-intel.jobs_curated.eval_parsed` b ON a.id = b.id AND a.run = 1 AND b.run = 2
ORDER BY 1, 2, 3;
