"""The demo's logic, with the model behind a provider. No web code here."""
import datetime
import os

import prompts
from agent_bridge import Extraction, Screening, redact
from fallback import find_skills
from providers import ProviderError
from schemas import SkillList
from scoring import band_and_score, trust_breakdown


def as_of():
    return datetime.date.today().isoformat()


def extract_skills(provider, text, version=None):
    """Returns (skills, source). Falls back to the rule-based finder if the model fails."""
    try:
        prompt = prompts.render("extract_skills", version, text=text)
        skills = provider.ask(prompt, SkillList).skills
        return _dedupe(skills), "model"
    except ProviderError:
        return find_skills(text), "fallback"


def screen(provider, resume_text, job_description, required, min_years, version=None):
    """Extract -> redact -> screen on redacted text only -> plain-code fit and illustrative score."""
    version = version or os.environ.get("PROMPT_VERSION", "v1")
    today = as_of()

    ex = provider.ask(prompts.render("extract_resume", version, as_of=today, resume=resume_text), Extraction)
    redacted = redact(resume_text, ex)

    if not required:
        required, _ = extract_skills(provider, job_description, version)
        if not required:
            raise ValueError("no required skills could be found in the job description")

    answer = provider.ask(
        prompts.render("screen", version, as_of=today, requirements=required, resume=redacted), Screening)
    found = {c.requirement.lower(): c.present for c in answer.checks}
    fit = band_and_score(required, found, answer.years_experience, min_years)
    fit["years"] = answer.years_experience
    checks = [c.model_dump() for c in answer.checks]
    return {
        "prompt_version": version,
        "required": required,
        "skills": _dedupe(ex.skills),
        "years_experience": answer.years_experience,
        "fit": {**fit, "checks": checks},
        "trust_score": trust_breakdown(checks, required, answer.years_experience, min_years),
        "redacted_resume": redacted,
    }


def _dedupe(items):
    seen, out = set(), []
    for s in items:
        k = s.strip().lower()
        if k and k not in seen:
            seen.add(k)
            out.append(s.strip())
    return out
