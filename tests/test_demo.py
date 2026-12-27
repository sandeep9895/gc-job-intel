"""Tests for the FastAPI demo. The model is a FakeProvider; nothing touches the network."""
import importlib.util
import os
import sys

import pytest
from fastapi.testclient import TestClient

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "demo"))

import prompts  # noqa: E402
import service  # noqa: E402
from agent_bridge import Extraction, Screening, SkillCheck  # noqa: E402
from app import create_app  # noqa: E402
from providers import FakeProvider, GeminiProvider, ProviderError  # noqa: E402
from schemas import SkillList  # noqa: E402
from scoring import band_and_score, trust_breakdown  # noqa: E402

RESUME = open(os.path.join(ROOT, "demo", "fixtures", "synthetic_resume.txt"), encoding="utf-8").read()
JOB = open(os.path.join(ROOT, "demo", "fixtures", "synthetic_job.txt"), encoding="utf-8").read()


def extraction():
    return Extraction(
        name="Jordan Avery", aliases=[], email="jordan.avery@example.com", phone="(555) 010-0142",
        location="Springfield, IL", current_title="Data Engineer",
        skills=["Python", "SQL", "BigQuery", "Apache Beam", "Terraform", "python"], years_experience=5,
        other_people=["Casey Morgan"], other_contacts=["casey.morgan@example.com"])


def screening(present=(True, True, True), years=5, evidence=True):
    reqs = ["Python", "SQL", "BigQuery"]
    return Screening(
        checks=[SkillCheck(requirement=r, present=p, evidence="line from resume" if (p and evidence) else "")
                for r, p in zip(reqs, present)],
        years_experience=years)


def client(answers=None):
    base = {Extraction: extraction(), Screening: screening(), SkillList: SkillList(skills=["Python", "SQL"])}
    base.update(answers or {})
    fake = FakeProvider(base)
    return TestClient(create_app(fake)), fake


# ---------- API ----------
def test_health():
    c, _ = client()
    r = c.get("/health")
    assert r.status_code == 200 and r.json()["status"] == "ok" and "v1" in r.json()["prompt_versions"]


def test_screen_returns_fit_and_illustrative_trust_score():
    c, _ = client()
    r = c.post("/screen", json={"resume_text": RESUME, "required": ["Python", "SQL", "BigQuery"], "min_years": 3})
    assert r.status_code == 200
    body = r.json()
    assert body["fit"]["band"] == "strong" and body["fit"]["score"] == 100
    ts = body["trust_score"]
    assert ts["illustrative"] is True and "not the Get Connected Trust Score" in ts["note"]
    assert ts["total"] == 100.0 and ts["max_total"] == 100
    assert {p["name"] for p in ts["parts"]} == {"skill_coverage", "experience", "evidence_quoted"}


def test_screen_response_contains_no_identifiers():
    c, _ = client()
    r = c.post("/screen", json={"resume_text": RESUME, "required": ["Python"], "min_years": 0})
    text = r.text
    for secret in ["Jordan", "jordan.avery@example.com", "555", "Springfield", "Casey", "linkedin.com/in"]:
        assert secret not in text, secret


def test_screening_prompt_sees_only_redacted_text():
    c, fake = client()
    c.post("/screen", json={"resume_text": RESUME, "required": ["Python", "SQL", "BigQuery"]})
    assert "Jordan" in fake.prompts[0]                 # extraction sees the raw synthetic resume
    for secret in ["Jordan", "jordan.avery@example.com", "555", "Casey"]:
        assert secret not in fake.prompts[1], secret   # screening does not


def test_screen_derives_requirements_from_job_description():
    c, fake = client()
    r = c.post("/screen", json={"resume_text": RESUME, "job_description": JOB})
    assert r.status_code == 200 and r.json()["required"] == ["Python", "SQL"]
    assert len(fake.prompts) == 3                      # extract resume, extract skills from JD, screen


def test_screen_needs_requirements_or_a_job_description():
    c, _ = client()
    assert c.post("/screen", json={"resume_text": RESUME}).status_code == 422


def test_screen_rejects_oversized_text():
    c, _ = client()
    r = c.post("/screen", json={"resume_text": "x" * 20_001, "required": ["Python"]})
    assert r.status_code == 422


def test_screen_returns_502_without_leaking_details_when_the_model_fails():
    c, _ = client({Screening: ProviderError("secret internal detail")})
    r = c.post("/screen", json={"resume_text": RESUME, "required": ["Python"]})
    assert r.status_code == 502 and "secret" not in r.text


def test_extract_skills_uses_the_model_and_dedupes():
    c, _ = client({SkillList: SkillList(skills=["Python", "python", " SQL "])})
    r = c.post("/extract-skills", json={"text": JOB})
    assert r.json() == {"skills": ["Python", "SQL"], "source": "model"}


def test_extract_skills_falls_back_to_rules_when_the_model_fails():
    c, _ = client({SkillList: ProviderError("down")})
    r = c.post("/extract-skills", json={"text": JOB})
    body = r.json()
    assert body["source"] == "fallback"
    assert {"Python", "SQL", "BigQuery", "Terraform", "Apache Beam"} <= set(body["skills"])


# ---------- scoring ----------
def test_band_rule_matches_the_existing_agent():
    """The demo's band rule must stay identical to fde-field-kit/agent/pipeline.py."""
    spec = importlib.util.spec_from_file_location(
        "agent_for_parity", os.path.join(ROOT, "fde-field-kit", "agent", "pipeline.py"))
    agent = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(agent)
    job = {"required": ["Python", "SQL", "BigQuery"], "min_years": 3}
    for present in [(True, True, True), (True, True, False), (True, False, False), (False, False, False)]:
        for years in [0, 2, 3, 8]:
            answer = screening(present, years)
            agent._ask = lambda prompt, schema, tries=4, a=answer: a
            expected = agent.screen("x", job)
            found = {c.requirement.lower(): c.present for c in answer.checks}
            got = band_and_score(job["required"], found, years, 3)
            assert (got["band"], got["score"], got["missing"], got["short"]) == (
                expected["band"], expected["score"], expected["missing"], expected["short"]), (present, years)


def test_trust_parts_add_up_and_explain_themselves():
    checks = [{"requirement": "Python", "present": True, "evidence": "uses Python"},
              {"requirement": "SQL", "present": True, "evidence": ""},
              {"requirement": "BigQuery", "present": False, "evidence": ""}]
    t = trust_breakdown(checks, ["Python", "SQL", "BigQuery"], years=2, min_years=4)
    by = {p["name"]: p for p in t["parts"]}
    assert by["skill_coverage"]["points"] == 33.3        # 2 of 3 skills
    assert by["experience"]["points"] == 12.5            # 2 of 4 years
    assert by["evidence_quoted"]["points"] == 12.5       # 1 of 2 matched skills quoted
    assert t["total"] == round(sum(p["points"] for p in t["parts"]), 1)
    assert all(p["detail"] for p in t["parts"])


def test_trust_score_with_nothing_matched_is_zero_not_an_error():
    checks = [{"requirement": "Python", "present": False, "evidence": ""}]
    assert trust_breakdown(checks, ["Python"], years=0, min_years=2)["total"] == 0.0


# ---------- prompts and providers ----------
def test_prompt_versions_are_loaded_by_name_and_braces_in_resumes_are_safe():
    assert prompts.available_versions() == ["v1", "v2"]
    out = prompts.render("extract_skills", "v1", text="uses {curly} braces and {0}")
    assert "{curly}" in out and "{0}" in out
    with pytest.raises(FileNotFoundError):
        prompts.load("screen", "v999")


class _Models:
    def __init__(self, outcomes):
        self.outcomes, self.calls = list(outcomes), 0

    def generate_content(self, **kw):
        self.calls += 1
        o = self.outcomes.pop(0)
        if isinstance(o, Exception):
            raise o
        return type("R", (), {"text": o})()


def _gemini(outcomes, monkeypatch, tries=3):
    monkeypatch.setattr("providers.time.sleep", lambda s: None)
    fake_client = type("C", (), {"models": _Models(outcomes)})()
    return GeminiProvider(client=fake_client, tries=tries), fake_client


def test_gemini_provider_retries_then_validates(monkeypatch):
    p, c = _gemini([RuntimeError("429"), "not json", '{"skills": ["Python"]}'], monkeypatch)
    assert p.ask("q", SkillList).skills == ["Python"] and c.models.calls == 3


def test_gemini_provider_raises_provider_error_after_last_try(monkeypatch):
    p, c = _gemini(["bad", "bad"], monkeypatch, tries=2)
    with pytest.raises(ProviderError):
        p.ask("q", SkillList)
    assert c.models.calls == 2


def test_service_screen_rejects_a_job_description_with_no_skills():
    fake = FakeProvider({Extraction: extraction(), SkillList: SkillList(skills=[])})
    with pytest.raises(ValueError):
        service.screen(fake, RESUME, "nothing useful here", [], 0)
