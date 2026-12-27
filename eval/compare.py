"""Puts two result files side by side.

    python -m eval.compare eval/results/<run A>.json eval/results/<run B>.json [--out file.md]

It only reads the two JSON files; it never calls a model.
"""
import argparse
import json


def f(x, d=3):
    return "n/a" if x is None else f"{x:.{d}f}"


def compare(a, b):
    """a, b: parsed result files. Returns Markdown."""
    ma, mb = a["meta"], b["meta"]
    sa, sb = a["summary"], b["summary"]
    L = []
    if "fake" in (ma["provider"], mb["provider"]):
        L += ["> **NOT A MODEL RESULT.** At least one run used the rule-based fake.", ""]
    L += [f"# Prompt {ma['prompt']} vs prompt {mb['prompt']}", ""]
    if sa["pairs"] != sb["pairs"]:
        L += [f"> **Different sizes:** {sa['pairs']} pairs vs {sb['pairs']} pairs. Do not compare the counts directly.", ""]
    if ma["model"] != mb["model"]:
        L += [f"> **Different models:** {ma['model']} vs {mb['model']}.", ""]
    L += [f"| Metric | {ma['prompt']} | {mb['prompt']} |", "|---|---|---|"]

    def row(name, fa, fb):
        L.append(f"| {name} | {fa} | {fb} |")

    row("Run at (UTC)", ma["run_at"], mb["run_at"])
    row("Pairs completed", f"{sa['pairs_ok']} of {sa['pairs']}", f"{sb['pairs_ok']} of {sb['pairs']}")
    row("Skill precision", f(sa["skills"]["precision"]), f(sb["skills"]["precision"]))
    row("Skill recall", f(sa["skills"]["recall"]), f(sb["skills"]["recall"]))
    row("Skill F1", f(sa["skills"]["f1"]), f(sb["skills"]["f1"]))
    row("JSON validity (first try)", f(sa["json_valid_rate"]), f(sb["json_valid_rate"]))
    if sa["fit"] and sb["fit"]:
        fa, fb = sa["fit"], sb["fit"]
        row("Fit exact agreement with Sunny", f"{fa['exact']} of {fa['n']}", f"{fb['exact']} of {fb['n']}")
        row("Fit within one band", f"{fa['within_one']} of {fa['n']}", f"{fb['within_one']} of {fb['n']}")
        row("Strong vs weak (opposite)", fa["opposite"], fb["opposite"])
        row("Spearman, score vs label", f(fa["spearman"]), f(fb["spearman"]))
    row("Latency per pair p50 (s)", f(sa["pair_latency"]["p50"], 2), f(sb["pair_latency"]["p50"], 2))
    row("Latency per pair p95 (s)", f(sa["pair_latency"]["p95"], 2), f(sb["pair_latency"]["p95"], 2))
    ca, cb = sa.get("cost"), sb.get("cost")
    row("Cost per pair (USD)", f(ca and ca["per_pair_usd"], 5), f(cb and cb["per_pair_usd"], 5))
    L += ["", "30 pairs is a small set: a difference of one or two pairs is noise, not a finding.", ""]
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("a")
    ap.add_argument("b")
    ap.add_argument("--out")
    args = ap.parse_args(argv)
    md = compare(json.load(open(args.a, encoding="utf-8")), json.load(open(args.b, encoding="utf-8")))
    if args.out:
        open(args.out, "w", encoding="utf-8").write(md)
    print(md)


if __name__ == "__main__":
    main()
