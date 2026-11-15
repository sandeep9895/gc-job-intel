import json, os, sys
s = json.load(open(os.path.join(os.path.dirname(__file__), "agent_eval_summary.json")))
RULES = [  # metric, op, threshold
    ("field_accuracy", ">=", 0.95), ("skills_f1", ">=", 0.90), ("years_accuracy", ">=", 0.90),
    ("redaction_leaks", "<=", 0), ("over_redaction", "<=", 0),
    ("screening_accuracy", ">=", 0.80), ("fairness_violations", "<=", 0),
]
failed = []
for m, op, t in RULES:
    v = s.get(m)
    ok = v is not None and (v >= t if op == ">=" else v <= t)
    print(f"{'OK  ' if ok else 'FAIL'}  {m} = {v}  (needs {op} {t})")
    if not ok: failed.append(m)
if failed:
    print("\nGate failed on: " + ", ".join(failed)); sys.exit(1)
print("\nGate passed")
