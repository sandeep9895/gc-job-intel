"""A deterministic stand-in for Gemini, used ONLY to test the harness (smoke test in CI).

It reads the prompt and the golden file and answers by simple rules. Its numbers say nothing about
any real model, and run.py stamps every fake report "NOT A MODEL RESULT".
"""
import ast
import json
import os
import re

from agent_bridge import Extraction, Screening, SkillCheck
from providers import FakeProvider
from schemas import SkillList

GOLDEN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "golden.jsonl")


def _years(text):
    m = re.search(r"(\d+)\s+years?", text)
    return int(m.group(1)) if m else 0


def build(golden_path=GOLDEN):
    rows = [json.loads(line) for line in open(golden_path, encoding="utf-8")]
    skills_by_resume = {r["resume"]: r["expected_skills"] for r in rows}

    def resume_in(prompt):
        return prompt.split("RESUME:\n", 1)[1].strip()

    def extraction(prompt):
        resume = resume_in(prompt)
        name = resume.split(",")[0]
        return Extraction(name=name, aliases=[], email="", phone="", location="", current_title="",
                          skills=skills_by_resume.get(resume, []), years_experience=_years(resume),
                          other_people=[], other_contacts=[])

    def screening(prompt):
        resume = resume_in(prompt).lower()
        reqs = ast.literal_eval(prompt.split("REQUIREMENTS: ", 1)[1].split("\n", 1)[0])
        checks = []
        for r in reqs:
            key = r.split()[0].lower()
            present = key in resume
            checks.append(SkillCheck(requirement=r, present=present, evidence=key if present else ""))
        return Screening(checks=checks, years_experience=_years(resume))

    provider = FakeProvider({Extraction: extraction, Screening: screening, SkillList: SkillList(skills=[])})
    provider.name = "fake"
    provider.last_usage = (400, 120)
    return provider
