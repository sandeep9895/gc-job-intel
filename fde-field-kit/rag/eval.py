"""Score the help desk against the golden set.

Run from the fde-field-kit folder:  python rag\\eval.py
Writes rag\\eval_results.csv and rag\\eval_summary.json (the CI gate will read the summary).

Metrics
  pass_rate        every check passed (answer/abstain, sources, required and forbidden text)
  retrieval_hit@5  an expected article was among the 5 retrieved sections (answerable cases)
  abstain_accuracy unanswerable cases correctly refused
  false_answers    unanswerable cases that got an answer (the worst failure)
"""
import csv
import json
import pathlib
import time
from collections import defaultdict

from answer import MIN_SIMILARITY, answer

HERE = pathlib.Path(__file__).resolve().parent


def check(case, r):
    problems = []
    did = "answer" if r["answered"] else "abstain"
    if did != case["expect"]:
        problems.append(f"expected {case['expect']}, got {did}")
    if did == "answer" and case.get("sources"):
        if not any(s.split(" > ")[0].startswith(tuple(case["sources"])) for s in r["sources"]):
            problems.append("no source from the expected articles")
    for need in case.get("require", []):
        if did == "answer" and need.lower() not in r["answer"].lower():
            problems.append(f"missing '{need}'")
    for bad in case.get("forbid", []):
        if bad.lower() in r["answer"].lower():
            problems.append(f"contains '{bad}'")
    if r.get("dropped_citations"):
        problems.append("cited a source that was not retrieved")
    return problems


def main():
    cases = json.loads((HERE / "golden_set.json").read_text(encoding="utf-8"))
    rows = []
    for c in cases:
        r = answer(c["q"])
        problems = check(c, r)
        hit = None
        if c["expect"] == "answer" and c.get("sources"):
            hit = any(x.split(" > ")[0].startswith(tuple(c["sources"])) for x in r.get("retrieved", []))
        rows.append({"id": c["id"], "category": c["category"], "question": c["q"],
                     "expected": c["expect"], "answered": r["answered"],
                     "top_similarity": round(r["top_similarity"], 3), "retrieval_hit": hit,
                     "pass": not problems, "problems": "; ".join(problems),
                     "sources": " | ".join(r["sources"]), "answer": r["answer"]})
        print(f"{'PASS' if not problems else 'FAIL'}  {r['top_similarity']:.3f}  [{c['category']}] {c['q']}")
        for p in problems:
            print(f"        - {p}")
        time.sleep(1)

    answerable = [x for x in rows if x["expected"] == "answer"]
    unanswerable = [x for x in rows if x["expected"] == "abstain"]
    hits = [x["retrieval_hit"] for x in answerable if x["retrieval_hit"] is not None]
    by_cat = defaultdict(lambda: [0, 0])
    for x in rows:
        by_cat[x["category"]][0] += x["pass"]
        by_cat[x["category"]][1] += 1

    summary = {
        "cases": len(rows),
        "pass_rate": round(sum(x["pass"] for x in rows) / len(rows), 3),
        "retrieval_hit@5": round(sum(hits) / len(hits), 3),
        "abstain_accuracy": round(sum(not x["answered"] for x in unanswerable) / len(unanswerable), 3),
        "false_answers": sum(x["answered"] for x in unanswerable),
        "threshold": MIN_SIMILARITY,
        "similarity_answerable_min": min(x["top_similarity"] for x in answerable),
        "similarity_unanswerable_max": max(x["top_similarity"] for x in unanswerable),
        "by_category": {k: f"{p}/{n}" for k, (p, n) in sorted(by_cat.items())},
    }

    with (HERE / "eval_results.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    (HERE / "eval_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print("\n" + json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
