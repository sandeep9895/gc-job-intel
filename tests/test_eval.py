"""Tests for the evaluation harness (eval/). No model calls: the fake provider and canned numbers only."""
import json
import os
import sys
from collections import Counter

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# fde-field-kit/rag/eval.py also answers to `import eval`; put the repo root first so the harness wins.
sys.path.insert(0, ROOT)
sys.path.insert(1, os.path.join(ROOT, "demo"))

from eval import compare, make_golden, metrics, run  # noqa: E402
from providers import GeminiProvider  # noqa: E402
from schemas import SkillList  # noqa: E402

assert os.path.dirname(os.path.abspath(run.__file__)) == os.path.join(ROOT, "eval")


# ---------- metrics ----------
def test_skill_prf_counts_and_normalizes():
    r = metrics.skill_prf([(["Python", " sql ", "Excel"], ["python", "SQL", "Tableau"])])
    assert (r["tp"], r["fp"], r["fn"]) == (2, 1, 1)
    assert r["precision"] == pytest.approx(2 / 3) and r["recall"] == pytest.approx(2 / 3)


def test_skill_prf_micro_averages_across_pairs_and_handles_empty():
    r = metrics.skill_prf([(["a"], ["a"]), ([], [])])
    assert (r["tp"], r["fp"], r["fn"], r["f1"]) == (1, 0, 0, 1.0)
    assert metrics.skill_prf([([], [])])["f1"] == 0.0


def test_percentile_interpolates():
    assert metrics.percentile([1, 2, 3, 4], 50) == 2.5
    assert metrics.percentile([10], 95) == 10
    assert metrics.percentile([], 50) is None
    assert metrics.percentile(list(range(1, 101)), 95) == pytest.approx(95.05)


def test_spearman_known_values_and_ties():
    assert metrics.spearman([1, 2, 3, 4], [10, 20, 30, 40]) == pytest.approx(1.0)
    assert metrics.spearman([1, 2, 3, 4], [4, 3, 2, 1]) == pytest.approx(-1.0)
    assert metrics.spearman([1, 1, 1], [1, 2, 3]) is None          # no variation
    assert metrics.spearman([1, 2], [1, 2]) is None                # too few points
    assert metrics.spearman([1, 2, 2, 4], [1, 2, 3, 4]) == pytest.approx(0.9486833, abs=1e-6)


def test_fit_agreement_counts():
    rows = [{"band": "strong", "score": 90, "label": "S"},
            {"band": "weak", "score": 10, "label": "S"},       # opposite
            {"band": "partial", "score": 50, "label": "S"},    # within one
            {"band": "partial", "score": 50, "label": "P"}]
    a = metrics.fit_agreement(rows)
    assert (a["n"], a["exact"], a["within_one"], a["opposite"]) == (4, 2, 3, 1)
    assert a["matrix"]["S"] == {"S": 1, "P": 1, "W": 1} and a["matrix"]["P"]["P"] == 1


def test_price_period_and_cost():
    pricing = json.load(open(os.path.join(ROOT, "eval", "pricing.json"), encoding="utf-8"))
    intro, standard = metrics.price_for(pricing, "2026-12-31"), metrics.price_for(pricing, "2027-01-01")
    assert intro["name"] == "introductory" and standard["name"] == "standard"
    assert metrics.cost_usd(1_000_000, 1_000_000, intro) == pytest.approx(4.5)
    assert metrics.cost_usd(1_000_000, 1_000_000, standard) == pytest.approx(9.0)
    assert "source" in pricing and "retrieved" in pricing


# ---------- golden set ----------
def load_golden():
    return [json.loads(line) for line in open(os.path.join(ROOT, "eval", "golden.jsonl"), encoding="utf-8")]


def test_golden_set_shape():
    rows = load_golden()
    assert len(rows) == 30 and len({r["id"] for r in rows}) == 30
    assert Counter(r["label"] for r in rows) == {"S": 12, "P": 11, "W": 7}   # Sunny's labels, per the Module 7 README
    assert all(r["required"] and isinstance(r["min_years"], int) for r in rows)
    assert all(isinstance(r["expected_skills"], list) for r in rows)


def test_golden_file_matches_its_generator():
    """Edits go in eval/make_golden.py, then regenerate; the committed file must not drift."""
    assert make_golden.build() == load_golden()


# ---------- runner and comparison (fake provider) ----------
def test_smoke_run_with_fake_provider(tmp_path):
    s = run.main(["--provider", "fake", "--limit", "5", "--out", str(tmp_path)])
    files = sorted(p.name for p in tmp_path.iterdir())
    assert len(files) == 2 and files[0].endswith("_fake_v1.json") and files[1].endswith("_fake_v1.md")
    md = (tmp_path / files[1]).read_text(encoding="utf-8")
    assert "NOT A MODEL RESULT" in md and "Skill precision" in md and "Confusion matrix" in md
    assert s["pairs"] == 5 and s["pairs_ok"] == 5 and s["calls"] == 10 and s["json_valid_rate"] == 1.0
    assert s["cost"] is not None


def test_run_counts_failed_calls():
    from providers import FakeProvider, ProviderError
    from agent_bridge import Extraction
    bad = FakeProvider({Extraction: ProviderError("down")})
    results, calls, aborted = run.evaluate(bad, load_golden()[:2], "v1")
    s = run.summarize(results, calls, None, aborted)
    assert s["pairs_ok"] == 0 and s["json_valid_rate"] == 0.0 and s["fit"] is None and s["cost"] is None
    assert "Spearman" not in run.render({"provider": "gemini", "prompt": "v1", "model": "m", "run_at": "x"}, s)


def test_compare_flags_fake_and_size_mismatch(tmp_path):
    a = run.main(["--provider", "fake", "--limit", "5", "--out", str(tmp_path)])
    run.main(["--provider", "fake", "--limit", "3", "--prompt", "v2", "--out", str(tmp_path)])
    j = sorted(tmp_path.glob("*.json"))
    md = compare.compare(json.loads(j[0].read_text()), json.loads(j[1].read_text()))
    assert "NOT A MODEL RESULT" in md and "Different sizes" in md and "noise" in md
    assert a["pairs"] == 5


def test_gemini_provider_records_token_usage(monkeypatch):
    usage = type("U", (), {"prompt_token_count": 120, "candidates_token_count": 35})()
    resp = type("R", (), {"text": '{"skills": ["Python"]}', "usage_metadata": usage})()
    models = type("M", (), {"generate_content": lambda self, **kw: resp})()
    p = GeminiProvider(client=type("C", (), {"models": models})(), tries=1)
    assert p.ask("q", SkillList).skills == ["Python"] and p.last_usage == (120, 35)


def test_cost_cap_stops_the_run_and_says_so(tmp_path):
    from eval import fake_model
    price = {"name": "test", "input_per_million": 1_000_000.0, "output_per_million": 0.0}   # $1 per input token
    results, calls, aborted = run.evaluate(fake_model.build(), load_golden()[:5], "v1", price, max_usd=1.0)
    assert aborted is True and len(results) == 1                 # stopped before the second pair
    s = run.summarize(results, calls, price, aborted)
    assert "ABORTED at the cost cap" in run.render({"provider": "gemini", "prompt": "v1", "model": "m", "run_at": "x"}, s)


def test_no_cap_means_no_abort():
    from eval import fake_model
    results, _, aborted = run.evaluate(fake_model.build(), load_golden()[:3], "v1")
    assert aborted is False and len(results) == 3
