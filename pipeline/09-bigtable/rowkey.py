"""Row-key design for the ghost-job serving table.

key = <company_name>#<job_id zero-padded to 12 digits>

- A point read needs (company_name, job_id): one row, one read.
- All postings of one company sit next to each other, so "every posting for company X" is one
  range read (prefix scan), not a full-table scan.
- No timestamp in the key (the score is a snapshot), so no reverse-timestamp trick is needed.
- Writes: 123k rows loaded once in small batches. Hotspotting would matter for a live write stream
  keyed by a sequential id or a timestamp; neither is in this key. The remaining risk is a few very
  large companies concentrating reads on one tablet; salting (a hash prefix) would spread that, at
  the price of making company range scans a fan-out. Not needed at this size.
"""

SEP = "#"
UNKNOWN_COMPANY = "(unknown)"


def make_key(company_name, job_id):
    company = (company_name or "").strip() or UNKNOWN_COMPANY
    if SEP in company:
        company = company.replace(SEP, " ")
    return f"{company}{SEP}{int(job_id):012d}".encode("utf-8")


def company_range(company_name):
    """(start, end) byte keys covering every row of one company; end is exclusive."""
    company = (company_name or "").strip() or UNKNOWN_COMPANY
    prefix = f"{company.replace(SEP, ' ')}{SEP}".encode("utf-8")
    return prefix, prefix[:-1] + bytes([prefix[-1] + 1])
