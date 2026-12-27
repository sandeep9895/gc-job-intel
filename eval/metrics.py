"""Pure metric functions for the evaluation. No model calls, no I/O."""
import math
import re

BAND_TO_LABEL = {"strong": "S", "partial": "P", "weak": "W"}
ORDER = {"W": 0, "P": 1, "S": 2}


def norm_skill(s):
    return re.sub(r"\s+", " ", s.strip().lower()).strip(" .,;:")


def skill_prf(pairs):
    """pairs: list of (predicted_skills, expected_skills). Micro-averaged over all pairs; strict match
    after lowercasing and trimming. Returns dict with precision, recall, f1 and the raw counts."""
    tp = fp = fn = 0
    for pred, exp in pairs:
        p, e = {norm_skill(x) for x in pred}, {norm_skill(x) for x in exp}
        tp += len(p & e)
        fp += len(p - e)
        fn += len(e - p)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"precision": precision, "recall": recall, "f1": f1, "tp": tp, "fp": fp, "fn": fn}


def percentile(values, q):
    """Linear-interpolated percentile (q in 0..100). None for an empty list."""
    if not values:
        return None
    v = sorted(values)
    k = (len(v) - 1) * q / 100
    lo, hi = math.floor(k), math.ceil(k)
    return v[lo] + (v[hi] - v[lo]) * (k - lo)


def _ranks(values):
    """Average ranks (ties share the mean rank)."""
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        for k in range(i, j + 1):
            ranks[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return ranks


def spearman(x, y):
    """Spearman rank correlation; None if either side has no variation or fewer than 3 points."""
    if len(x) != len(y) or len(x) < 3:
        return None
    rx, ry = _ranks(x), _ranks(y)
    mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = math.sqrt(sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry))
    return num / den if den else None


def fit_agreement(rows):
    """rows: list of dicts with band ('strong'/'partial'/'weak'), score (0-100), label ('S'/'P'/'W')."""
    n = len(rows)
    pred = [BAND_TO_LABEL[r["band"]] for r in rows]
    exact = sum(p == r["label"] for p, r in zip(pred, rows))
    within_one = sum(abs(ORDER[p] - ORDER[r["label"]]) <= 1 for p, r in zip(pred, rows))
    opposite = sum({p, r["label"]} == {"S", "W"} for p, r in zip(pred, rows))
    matrix = {t: {p: 0 for p in "SPW"} for t in "SPW"}   # matrix[true][predicted]
    for p, r in zip(pred, rows):
        matrix[r["label"]][p] += 1
    rho = spearman([r["score"] for r in rows], [ORDER[r["label"]] for r in rows])
    return {"n": n, "exact": exact, "within_one": within_one, "opposite": opposite,
            "spearman": rho, "matrix": matrix}


def cost_usd(input_tokens, output_tokens, price):
    return (input_tokens * price["input_per_million"] + output_tokens * price["output_per_million"]) / 1_000_000


def price_for(pricing, date_iso):
    """Pick the price period that covers date_iso (YYYY-MM-DD)."""
    for p in pricing["periods"]:
        if ("through" in p and date_iso <= p["through"]) or ("from" in p and date_iso >= p["from"]):
            return p
    raise ValueError(f"no price period covers {date_iso}")
