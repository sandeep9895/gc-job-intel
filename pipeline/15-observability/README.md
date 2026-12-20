# Module 9: monitoring, alerting and cost

Status: **in progress (started 2026-12-20).** Nothing below is measured yet.

## Starting state (checked 2026-12-20)
- The daily snapshot is running: 8 snapshots from 2026-12-13 to 2026-12-20, 101 postings scored in each (the table it reads
  is small and static, so "rows processed" is flat).
- Two scheduled queries exist and their last runs succeeded: `daily_risk_snapshot` and the data-quality gate.
- A Cloud Monitoring log alert (scheduled-query failures to email) exists from Module 5.
