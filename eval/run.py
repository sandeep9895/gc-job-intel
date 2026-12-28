"""Runs the screening demo over eval/golden.jsonl and writes a results report.

    python -m eval.run --provider gemini --prompt v1     # real Gemini calls: costs money, run by hand
    python -m eval.run --provider fake --limit 5         # harness smoke test; NOT a model result

Writes eval/results/<UTC time>_<provider>_<prompt>.md and .json. Nothing is printed or stored beyond
the synthetic pairs and the model's answers about them.
"""
import argparse
import datetime
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "demo"))

import service  # noqa: E402
from providers import GeminiProvider, ProviderError  # noqa: E402

from eval import metrics  # noqa: E402

HERE = os.path.join(ROOT, "eval")


class Metered:
    """Wraps a provider and records every call: latency, success, tokens."""

    def __init__(self, inner):
        self.inner, self.name, self.calls = inner, inner.name, []

    def ask(self, prompt, schema):
        t0 = time.perf_counter()
        try:
            out = self.inner.ask(prompt, schema)
            ok = True
        except ProviderError:
            out, ok = None, False
        dt = time.perf_counter() - t0
        usage = getattr(self.inner, "last_usage", None) if ok else None
        self.calls.append({"seconds": dt, "ok": ok, "input_tokens": usage[0] if usage else None,
                           "output_tokens": usage[1] if usage else None})
        if not ok:
            raise ProviderError("call failed")
        return out


def load_golden(limit=None):
    rows = [json.loads(line) for line in open(os.path.join(HERE, "golden.jsonl"), encoding="utf-8")]
    return rows[:limit] if limit else rows


def evaluate(provider, rows, prompt_version, price=None, max_usd=None):
    """Runs every row. If a price and max_usd are given, stops before the next pair once the token cost
    so far passes max_usd, and the run is marked aborted."""
    metered = Metered(provider)
    results = []
    metered.aborted = False
    for r in rows:
        if price and max_usd is not None:
            spent = metrics.cost_usd(sum(c["input_tokens"] or 0 for c in metered.calls),
                                     sum(c["output_tokens"] or 0 for c in metered.calls), price)
            if spent >= max_usd:
                metered.aborted = True
                break
        before = len(metered.calls)
        t0 = time.perf_counter()
        try:
            out = service.screen(metered, r["resume"], r["job_description"], r["required"], r["min_years"],
                                 version=prompt_version)
            results.append({"id": r["id"], "ok": True, "seconds": time.perf_counter() - t0,
                            "band": out["fit"]["band"], "score": out["fit"]["score"], "label": r["label"],
                            "skills": out["skills"], "expected_skills": r["expected_skills"],
                            "years": out["years_experience"], "missing": out["fit"]["missing"]})
        except ProviderError:
            results.append({"id": r["id"], "ok": False, "seconds": time.perf_counter() - t0, "label": r["label"]})
        results[-1]["calls"] = len(metered.calls) - before
    return results, metered.calls, metered.aborted


def summarize(results, calls, price, aborted=False):
    ok = [r for r in results if r["ok"]]
    out = {
        "pairs": len(results), "pairs_ok": len(ok), "calls": len(calls), "aborted_at_cost_cap": aborted,
        "json_valid_calls": sum(c["ok"] for c in calls),
        "json_valid_rate": (sum(c["ok"] for c in calls) / len(calls)) if calls else None,
        "skills": metrics.skill_prf([(r["skills"], r["expected_skills"]) for r in ok]),
        "fit": metrics.fit_agreement(ok) if ok else None,
        "pair_latency": {"p50": metrics.percentile([r["seconds"] for r in results], 50),
                         "p95": metrics.percentile([r["seconds"] for r in results], 95)},
        "call_latency": {"p50": metrics.percentile([c["seconds"] for c in calls], 50),
                         "p95": metrics.percentile([c["seconds"] for c in calls], 95)},
    }
    toks = [c for c in calls if c["input_tokens"] is not None]
    out["tokens"] = {"input": sum(c["input_tokens"] for c in toks), "output": sum(c["output_tokens"] for c in toks),
                     "calls_with_usage": len(toks)}
    if price and toks and len(toks) == len(calls):
        total = metrics.cost_usd(out["tokens"]["input"], out["tokens"]["output"], price)
        out["cost"] = {"total_usd": total, "per_call_usd": total / len(calls), "per_pair_usd": total / len(results),
                       "price_period": price["name"]}
    else:
        out["cost"] = None
    return out


def f(x, digits=3):
    return "n/a" if x is None else f"{x:.{digits}f}"


def render(meta, s):
    fake = meta["provider"] == "fake"
    L = []
    if fake:
        L += ["> **NOT A MODEL RESULT.** This run used a rule-based fake to test the harness. Ignore every number below.", ""]
    if s.get("aborted_at_cost_cap"):
        L += ["> **ABORTED at the cost cap.** Only the pairs listed as completed were run; treat the numbers as partial.", ""]
    L += [f"# Evaluation run: prompt {meta['prompt']}, provider {meta['provider']}", "",
          f"- Run at: {meta['run_at']} (UTC). Model: {meta['model']}. Pairs: {s['pairs']} ({s['pairs_ok']} completed).",
          "- Data: 30 fictional resume and job pairs; reference labels are Sunny's blind labels; expected skills were drafted by Claude and reviewed by Sunny on 2026-12-27.",
          "- Calls were made with one attempt each (no retries), so the JSON validity rate is first-try validity.", ""]
    sk, ft = s["skills"], s["fit"]
    L += ["| Metric | Value |", "|---|---|",
          f"| Skill precision / recall / F1 (strict match, micro-average) | {f(sk['precision'])} / {f(sk['recall'])} / {f(sk['f1'])} |",
          f"| JSON validity rate (first try) | {f(s['json_valid_rate'])} ({s['json_valid_calls']} of {s['calls']} calls) |"]
    if ft:
        L += [f"| Fit band, exact agreement with Sunny | {ft['exact']} of {ft['n']} |",
              f"| Fit band, within one band | {ft['within_one']} of {ft['n']} |",
              f"| Fit band, strong vs weak (opposite) | {ft['opposite']} |",
              f"| Spearman correlation, score vs Sunny's label | {f(ft['spearman'])} |"]
    L += [f"| Latency per pair p50 / p95 (seconds) | {f(s['pair_latency']['p50'], 2)} / {f(s['pair_latency']['p95'], 2)} |",
          f"| Latency per call p50 / p95 (seconds) | {f(s['call_latency']['p50'], 2)} / {f(s['call_latency']['p95'], 2)} |",
          f"| Tokens in / out (all calls) | {s['tokens']['input']} / {s['tokens']['output']} |"]
    c = s["cost"]
    L += [f"| Cost per call / per pair (USD) | {'n/a' if not c or fake else f(c['per_call_usd'], 5) + ' / ' + f(c['per_pair_usd'], 5)} |",
          f"| Cost, whole run (USD) | {'n/a' if not c or fake else f(c['total_usd'], 4)} |", ""]
    if c and not fake:
        L += [f"Cost uses the {c['price_period']} price in eval/pricing.json (token counts times the published rate).", ""]
    if ft:
        m = ft["matrix"]
        L += ["Confusion matrix (rows Sunny, columns model):", "", "| Sunny \\ model | S | P | W |", "|---|---|---|---|"]
        L += [f"| {t} | {m[t]['S']} | {m[t]['P']} | {m[t]['W']} |" for t in "SPW"]
        L.append("")
    return "\n".join(L) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", choices=["gemini", "fake"], default="gemini")
    ap.add_argument("--prompt", default="v1")
    ap.add_argument("--limit", type=int, default=None, help="only the first N pairs")
    ap.add_argument("--max-usd", type=float, default=1.0, help="stop once the token cost passes this (default 1.00)")
    ap.add_argument("--out", default=os.path.join(HERE, "results"))
    args = ap.parse_args(argv)

    rows = load_golden(args.limit)
    if args.provider == "fake":
        from eval import fake_model
        provider, model = fake_model.build(), "fake"
    else:
        provider = GeminiProvider(tries=1)
        model = provider.model
    now = datetime.datetime.now(datetime.timezone.utc)
    pricing = json.load(open(os.path.join(HERE, "pricing.json"), encoding="utf-8"))
    price = metrics.price_for(pricing, now.date().isoformat())

    results, calls, aborted = evaluate(provider, rows, args.prompt, price, args.max_usd)
    s = summarize(results, calls, price, aborted)
    meta = {"run_at": now.strftime("%Y-%m-%d %H:%M"), "provider": args.provider, "prompt": args.prompt, "model": model}

    os.makedirs(args.out, exist_ok=True)
    stem = f"{now.strftime('%Y%m%dT%H%M%SZ')}_{args.provider}_{args.prompt}"
    with open(os.path.join(args.out, stem + ".md"), "w", encoding="utf-8") as fh:
        fh.write(render(meta, s))
    with open(os.path.join(args.out, stem + ".json"), "w", encoding="utf-8") as fh:
        json.dump({"meta": meta, "summary": s, "pairs": results}, fh, indent=1)
    print(os.path.join(args.out, stem + ".md"))
    return s


if __name__ == "__main__":
    main()
