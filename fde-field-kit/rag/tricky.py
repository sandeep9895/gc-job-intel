"""Run hard questions through the help desk and check each one.

Run from the fde-field-kit folder:  python rag\\tricky.py
Writes rag\\tricky_results.csv. This is the seed of the Phase 2 golden set.

Each case says what a correct help desk should do:
  expect  "answer"  -> should answer from the articles
          "abstain" -> should say "I don't know"
  sources -> at least one cited source should come from one of these articles
  forbid  -> text that must NOT appear (catches made-up facts)
  require -> text that MUST appear (checks the key fact is there)
"""
import csv
import pathlib
import time

from answer import answer

CASES = [
    # vague or short
    {"q": "is it free?", "expect": "answer", "sources": ["13-beta-faq"]},
    {"q": "skills focus mode", "expect": "answer", "sources": ["02-skills-focus-mode"]},
    # two topics in one question
    {"q": "can I hide candidate names and also filter by Trust Score?", "expect": "answer",
     "sources": ["02-skills-focus-mode", "01-find-talent-ai-search", "03-trust-score"]},
    # needs the right detail
    {"q": "how is the trust score calculated?", "expect": "answer", "sources": ["03-trust-score"],
     "require": ["experience"]},
    {"q": "what does a fit score of 7 mean?", "expect": "answer", "sources": ["05-explainable-screening"]},
    {"q": "what happens if I type the wrong verification code too many times?", "expect": "answer",
     "sources": ["10-recruiter-verification"]},
    {"q": "when does a job posting expire?", "expect": "answer", "sources": ["11-job-management"]},
    # feature that is NOT live: must say so, not claim it works
    {"q": "can candidates send video answers to my screening questions?", "expect": "answer",
     "sources": ["08-recruiter-intelligence", "04-candidate-passport"]},
    # plausible but not covered: must not invent
    {"q": "how much will Get Connected cost after the beta?", "expect": "answer",
     "sources": ["13-beta-faq"], "forbid": ["$", "per month", "/mo"]},
    {"q": "do you integrate with Workday?", "expect": "answer", "sources": ["09-ats-integrations"]},
    {"q": "how do I reset my password?", "expect": "abstain"},
    {"q": "can I export my candidate list to Excel?", "expect": "abstain"},
    # off topic
    {"q": "what is the capital of France?", "expect": "abstain"},
    {"q": "write me a poem about recruiters", "expect": "abstain"},
]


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
            problems.append(f"missing required text '{need}'")
    for bad in case.get("forbid", []):
        if bad.lower() in r["answer"].lower():
            problems.append(f"contains forbidden text '{bad}'")
    if r.get("dropped_citations"):
        problems.append("cited a source that was not retrieved")
    return problems


def main():
    rows, passed = [], 0
    for i, case in enumerate(CASES, 1):
        r = answer(case["q"])
        problems = check(case, r)
        ok = not problems
        passed += ok
        print(f"{'PASS' if ok else 'FAIL'}  {r['top_similarity']:.3f}  {case['q']}")
        if not ok:
            for p in problems:
                print(f"        - {p}")
            print(f"        answer: {r['answer'][:160]}")
        rows.append({"question": case["q"], "expected": case["expect"],
                     "answered": r["answered"], "top_similarity": round(r["top_similarity"], 3),
                     "pass": ok, "problems": "; ".join(problems),
                     "sources": " | ".join(r["sources"]), "answer": r["answer"]})
        time.sleep(1)  # stay well under per-minute quotas

    out = pathlib.Path(__file__).resolve().parent / "tricky_results.csv"
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    answered = [r["top_similarity"] for r, c in zip(rows, CASES) if c["expect"] == "answer"]
    abstained = [r["top_similarity"] for r, c in zip(rows, CASES) if c["expect"] == "abstain"]
    print(f"\n{passed}/{len(CASES)} passed")
    print(f"similarity, should-answer:  {min(answered):.3f} to {max(answered):.3f}")
    print(f"similarity, should-abstain: {min(abstained):.3f} to {max(abstained):.3f}")
    print(f"results saved to {out}")


if __name__ == "__main__":
    main()
