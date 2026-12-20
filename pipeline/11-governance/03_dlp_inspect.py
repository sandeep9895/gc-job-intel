#!/usr/bin/env python3
"""Cloud DLP (Sensitive Data Protection) content.inspect on:
  resumes  - the 5 fictional Build 3 resumes, scored with the same answer key and overlap rule
             as genai-builds/build3_name_redaction.sql (names caught, must-keep terms wrongly flagged)
  postings - a small random sample of posting descriptions; prints counts only, never the text.
Usage: python3 03_dlp_inspect.py resumes | postings
"""
import json
import subprocess
import sys
import urllib.error
import urllib.request

P = "gc-job-intel"
URL = f"https://dlp.googleapis.com/v2/projects/{P}/locations/us-central1/content:inspect"


def token():
    return subprocess.check_output(["gcloud", "auth", "print-access-token"]).decode().strip()


def bq(sql):
    out = subprocess.check_output(
        ["bq", "query", "--use_legacy_sql=false", "--format=json", "--max_rows=1000", sql],
        stderr=subprocess.DEVNULL)
    return json.loads(out)


def as_list(v):
    return json.loads(v) if isinstance(v, str) else v


def inspect(text, info_types, tok):
    body = {"item": {"value": text},
            "inspectConfig": {"infoTypes": [{"name": n} for n in info_types],
                              "minLikelihood": "POSSIBLE", "includeQuote": True}}
    req = urllib.request.Request(
        URL, data=json.dumps(body).encode(),
        headers={"Authorization": "Bearer " + tok, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req) as r:
            return json.load(r).get("result", {}).get("findings", [])
    except urllib.error.HTTPError as e:
        print("DLP error", e.code, e.read().decode()[:600])
        sys.exit(1)


def overlap(a, b):
    a, b = a.lower(), b.lower()
    return a in b or b in a


def resumes(tok):
    rows = bq(f"SELECT resume_id, resume_text, true_names, must_keep "
              f"FROM `{P}.jobs_curated.build3_resumes` ORDER BY resume_id")
    caught = names_total = wrong = keep_total = nbytes = 0
    for r in rows:
        text = r["resume_text"]
        nbytes += len(text.encode())
        findings = inspect(text, ["PERSON_NAME"], tok)
        found = [x.get("quote", "") for x in findings if x.get("quote")]
        names, keeps = as_list(r["true_names"]), as_list(r["must_keep"])
        missed = [t for t in names if not any(overlap(x, t) for x in found)]
        flagged = [k for k in keeps if any(overlap(x, k) for x in found)]
        caught += len(names) - len(missed)
        names_total += len(names)
        wrong += len(flagged)
        keep_total += len(keeps)
        print(f"resume {r['resume_id']}: detected={found} missed={missed} wrongly_flagged={flagged}")
    print(f"DLP PERSON_NAME: names caught {caught} of {names_total}; "
          f"must-keep terms wrongly flagged {wrong} of {keep_total}")
    print("For comparison (Build 3): Gemini 9 of 9, 0 of 17; NL API 8 of 9, 2 of 17")
    print(f"bytes inspected: {nbytes} (worst case at $3 per GB: ${nbytes / 1e9 * 3:.6f})")


def postings(tok):
    rows = bq(f"SELECT description FROM `{P}.jobs_curated.postings` TABLESAMPLE SYSTEM (1 PERCENT) "
              f"WHERE description IS NOT NULL LIMIT 200")
    types = ["PERSON_NAME", "EMAIL_ADDRESS", "PHONE_NUMBER"]
    total = {t: 0 for t in types}
    postings_with = {t: 0 for t in types}
    nbytes = 0
    for r in rows:
        text = r["description"]
        nbytes += len(text.encode())
        seen = set()
        for x in inspect(text, types, tok):
            t = x["infoType"]["name"]
            total[t] += 1
            seen.add(t)
        for t in seen:
            postings_with[t] += 1
    print(f"postings sampled: {len(rows)}")
    for t in types:
        print(f"{t}: {total[t]} findings in {postings_with[t]} postings")
    print(f"bytes inspected: {nbytes} (worst case at $3 per GB: ${nbytes / 1e9 * 3:.6f})")


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in ("resumes", "postings"):
        sys.exit(__doc__)
    {"resumes": resumes, "postings": postings}[sys.argv[1]](token())
