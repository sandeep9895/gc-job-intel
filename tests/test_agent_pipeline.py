"""Unit tests for the resume agent (fde-field-kit/agent/pipeline.py).

Gemini is never called: pipeline._ask is replaced by a fake, and the retry tests replace the
model client. The band rule and the redaction step are plain code, so they are tested directly.
"""
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "fde-field-kit", "agent"))

import pipeline as agent  # noqa: E402

TEXT = (
    "Devon Park (Dev Park)\n"
    "devon.park@example.com | (555) 123-4567 | Austin, TX\n"
    "https://www.linkedin.com/in/devonpark\n"
    "Skills: Python, SQL\n"
    "DEVON built pipelines. Reference: Sam Lee, sam@corp.example.com\n"
)


def make_extraction(**over):
    base = dict(
        name="Devon Park", aliases=["Dev Park"], email="devon.park@example.com",
        phone="(555) 123-4567", location="Austin, TX", current_title="Data Engineer",
        skills=["Python", "SQL"], years_experience=5, other_people=["Sam Lee"],
        other_contacts=["sam@corp.example.com"],
    )
    base.update(over)
    return agent.Extraction(**base)


# ---------- redaction ----------
def test_redact_removes_every_identifier():
    out = agent.redact(TEXT, make_extraction())
    for secret in ["Devon", "DEVON", "Dev Park", "devon.park@example.com", "555", "Austin",
                   "linkedin.com", "Sam Lee", "sam@corp.example.com"]:
        assert secret not in out, secret
    for tag in ["[NAME]", "[EMAIL]", "[PHONE]", "[LOCATION]", "[URL]", "[PERSON]"]:
        assert tag in out, tag
    assert "Skills: Python, SQL" in out          # non-identifying content is kept


def test_redact_is_case_insensitive_for_first_name():
    out = agent.redact("devon and DEVON and Devon", make_extraction())
    assert "devon" not in out.lower()


def test_redact_leaves_other_words_alone():
    out = agent.redact("Devonshire office", make_extraction(aliases=[]))
    assert "Devonshire" in out                     # whole-word match only


def test_redact_ignores_empty_fields():
    ex = make_extraction(aliases=[], other_people=[], other_contacts=[], phone="", email="", location="")
    assert agent.redact("plain text", ex) == "plain text"


# ---------- screening band rule (plain code, LLM output faked) ----------
JOB = {"required": ["Python", ["SQL", "BigQuery"]], "min_years": 3}


def fake_screening(present, years):
    """Build a Screening answer: present is a list of booleans, one per requirement in order."""
    reqs = ["Python", "SQL or BigQuery"]
    return agent.Screening(
        checks=[agent.SkillCheck(requirement=r, present=p, evidence="x" if p else "")
                for r, p in zip(reqs, present)],
        years_experience=years,
    )


def run_screen(monkeypatch, answer, job=JOB):
    monkeypatch.setattr(agent, "_ask", lambda prompt, schema, tries=4: answer)
    return agent.screen("redacted", job)


def test_strong_when_all_present_and_enough_years(monkeypatch):
    r = run_screen(monkeypatch, fake_screening([True, True], 5))
    assert (r["band"], r["score"], r["missing"], r["short"]) == ("strong", 100, [], False)


def test_partial_when_one_skill_missing(monkeypatch):
    r = run_screen(monkeypatch, fake_screening([True, False], 5))
    assert (r["band"], r["score"], r["missing"]) == ("partial", 50, ["SQL or BigQuery"])


def test_weak_when_two_skills_missing(monkeypatch):
    r = run_screen(monkeypatch, fake_screening([False, False], 5))
    assert (r["band"], r["score"]) == ("weak", 0)


def test_weak_when_a_skill_is_missing_and_years_are_short(monkeypatch):
    r = run_screen(monkeypatch, fake_screening([True, False], 1))
    assert (r["band"], r["short"], r["score"]) == ("weak", True, 35)


def test_partial_when_only_years_are_short(monkeypatch):
    r = run_screen(monkeypatch, fake_screening([True, True], 2))
    assert (r["band"], r["score"], r["short"]) == ("partial", 85, True)


def test_score_never_goes_below_zero(monkeypatch):
    r = run_screen(monkeypatch, fake_screening([False, False], 0))
    assert r["score"] == 0


def test_requirement_the_model_skips_counts_as_missing(monkeypatch):
    answer = agent.Screening(
        checks=[agent.SkillCheck(requirement="Python", present=True, evidence="x")], years_experience=5)
    r = run_screen(monkeypatch, answer)
    assert r["missing"] == ["SQL or BigQuery"]
    assert r["band"] == "partial"


def test_requirement_matching_ignores_case(monkeypatch):
    answer = agent.Screening(
        checks=[agent.SkillCheck(requirement="PYTHON", present=True, evidence="x"),
                agent.SkillCheck(requirement="sql or bigquery", present=True, evidence="x")],
        years_experience=5)
    assert run_screen(monkeypatch, answer)["band"] == "strong"


# ---------- end to end: screening only ever sees the redacted text ----------
def test_run_sends_only_redacted_text_to_screening(monkeypatch):
    prompts = []

    def fake_ask(prompt, schema, tries=4):
        prompts.append(prompt)
        return make_extraction() if schema is agent.Extraction else fake_screening([True, True], 5)

    monkeypatch.setattr(agent, "_ask", fake_ask)
    result = agent.run(TEXT, JOB)
    assert len(prompts) == 2
    assert "Devon" in prompts[0]                    # extraction sees the raw resume
    for secret in ["Devon", "devon.park@example.com", "555", "Sam Lee"]:
        assert secret not in prompts[1], secret      # screening does not
    assert result["screening"]["band"] == "strong"
    assert "[NAME]" in result["redacted"]


def test_run_without_a_job_skips_screening(monkeypatch):
    monkeypatch.setattr(agent, "_ask", lambda prompt, schema, tries=4: make_extraction())
    assert agent.run(TEXT)["screening"] is None


# ---------- retry and JSON validation (model client faked, sleep disabled) ----------
class FakeResponse:
    def __init__(self, text):
        self.text = text


class FakeModels:
    def __init__(self, outcomes):
        self.outcomes, self.calls = list(outcomes), 0

    def generate_content(self, **kwargs):
        self.calls += 1
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return FakeResponse(outcome)


class FakeClient:
    def __init__(self, outcomes):
        self.models = FakeModels(outcomes)


GOOD = '{"checks": [], "years_experience": 4}'


@pytest.fixture
def no_sleep(monkeypatch):
    monkeypatch.setattr(agent.time, "sleep", lambda s: None)


def test_ask_retries_after_transient_errors(monkeypatch, no_sleep):
    fake = FakeClient([RuntimeError("429"), RuntimeError("503"), GOOD])
    monkeypatch.setattr(agent, "_gen", lambda: fake)
    out = agent._ask("p", agent.Screening, tries=4)
    assert out.years_experience == 4 and fake.models.calls == 3


def test_ask_retries_after_invalid_json(monkeypatch, no_sleep):
    fake = FakeClient(["not json", GOOD])
    monkeypatch.setattr(agent, "_gen", lambda: fake)
    assert agent._ask("p", agent.Screening, tries=4).years_experience == 4
    assert fake.models.calls == 2


def test_ask_gives_up_after_the_last_try(monkeypatch, no_sleep):
    fake = FakeClient([RuntimeError("down")] * 3)
    monkeypatch.setattr(agent, "_gen", lambda: fake)
    with pytest.raises(RuntimeError, match="down"):
        agent._ask("p", agent.Screening, tries=3)
    assert fake.models.calls == 3
