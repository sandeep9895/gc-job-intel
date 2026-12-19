-- Where the model (run 1) disagrees with Sunny's label, with the model's own reason, so each miss can be read.
SELECT m.id, l.label AS human, m.band AS model, m.score, SUBSTR(m.reason, 1, 220) AS reason
FROM `gc-job-intel.jobs_curated.eval_parsed` m
JOIN `gc-job-intel.jobs_curated.eval_labels` l USING (id)
WHERE l.rater = 'sunny' AND m.run = 1 AND (m.band IS NULL OR m.band != l.label)
ORDER BY m.id;
