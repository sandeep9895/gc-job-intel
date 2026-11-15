"""CI gate: fail the build if eval results drop below the agreed bar.

Run after eval.py:  python rag/gate.py
Exits 1 (fails the GitHub check) if any rule is broken.
"""
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent

# The bar. Change it deliberately, in a reviewed commit, never to make a failing run pass.
RULES = {
    "pass_rate": (">=", 0.95),
    "retrieval_hit@5": (">=", 0.95),
    "abstain_accuracy": (">=", 1.0),
    "false_answers": ("<=", 0),
}


def main():
    s = json.loads((HERE / "eval_summary.json").read_text(encoding="utf-8"))
    failed = []
    for key, (op, bar) in RULES.items():
        val = s[key]
        ok = val >= bar if op == ">=" else val <= bar
        print(f"{'OK  ' if ok else 'FAIL'}  {key} = {val}  (needs {op} {bar})")
        if not ok:
            failed.append(key)
    if failed:
        print(f"\nGate failed on: {', '.join(failed)}")
        sys.exit(1)
    print("\nGate passed.")


if __name__ == "__main__":
    main()
