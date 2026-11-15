"""Resume agent v1: extract -> redact -> screen.
Screening only ever sees the REDACTED resume, so names can't influence the score.
The LLM finds evidence; plain code applies the band rule, so every decision is auditable."""
import os, re, sys, time
from pydantic import BaseModel
from google.genai import types

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "rag"))
from common import client, GEN_LOCATION  # noqa: E402

MODEL = "gemini-3.8-flash"
AS_OF = "2026-11-01"
_ai = None


def _gen():
    global _ai
    if _ai is None:
        _ai = client(GEN_LOCATION)
    return _ai


def _ask(prompt, schema, tries=4):
    for i in range(tries):
        try:
            r = _gen().models.generate_content(
                model=MODEL, contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=0, response_mime_type="application/json", response_schema=schema))
            return schema.model_validate_json(r.text)
        except Exception as e:  # retry rate limits / transient errors
            if i == tries - 1:
                raise
            time.sleep(2 ** i * 3)


# ---------- 1. extract ----------
class Extraction(BaseModel):
    name: str
    aliases: list[str]           # other names the candidate goes by, e.g. "Lan Nguyen"
    email: str
    phone: str
    location: str
    current_title: str
    skills: list[str]
    years_experience: int
    other_people: list[str]      # names of anyone else (references, managers)
    other_contacts: list[str]    # their emails / phones / URLs, plus the candidate's profile URLs


def extract(text):
    prompt = f"""Extract facts from this resume. Copy name, email, phone and location EXACTLY as written
(keep odd formats like "name [at] domain [dot] com"; phone without labels like "(mobile)").
name = the candidate's main name only. aliases = any other name they go by (e.g. in brackets), else [].
email = the address only, without any "mailto:" prefix.
current_title = title of the most recent role (career breaks are not roles).
skills = the items in the Skills / Tech / Toolbox line, copied as written. If there is no such line,
list every tool, technology or professional skill named anywhere (bullets, tables), copied as written.
years_experience = whole years of paid work as of {AS_OF}: merge overlapping jobs so months are not
counted twice, do not count career breaks, round down. "Present" means {AS_OF}.
other_people = names of any person who is not the candidate. other_contacts = their emails/phones, and
every profile URL (LinkedIn, GitHub, portfolio) of anyone. Use [] when none.

RESUME:
{text}"""
    return _ask(prompt, Extraction)


# ---------- 2. redact (deterministic, uses the extraction) ----------
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
URL = re.compile(r"(?:https?://)?(?:www\.)?(?:linkedin\.com|github\.com)/[\w\-/]+", re.I)
PHONE = re.compile(r"(?:\+?1[\s.-]?)?\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}")


def redact(text, ex: Extraction):
    out = text
    literal = [(ex.email, "[EMAIL]"), (ex.phone, "[PHONE]"), (ex.location, "[LOCATION]"), (ex.name, "[NAME]")]
    literal += [(a, "[NAME]") for a in ex.aliases]
    literal += [(c, "[CONTACT]") for c in ex.other_contacts] + [(p, "[PERSON]") for p in ex.other_people]
    for s, tag in sorted(literal, key=lambda x: -len(x[0])):   # longest first
        if s.strip():
            out = out.replace(s, tag)
    out = URL.sub("[URL]", out)
    out = EMAIL.sub("[EMAIL]", out)
    out = PHONE.sub("[PHONE]", out)
    out = re.sub(r"mailto:\[EMAIL\]", "[EMAIL]", out)
    firsts = {n.split()[0] for n in [ex.name, *ex.aliases] if n.split()}
    for first in firsts:   # first name used alone in a sentence; whole word, ANY case ("DEVON" vs "Devon")
        if len(first) > 1:
            out = re.sub(rf"\b{re.escape(first)}\b", "[NAME]", out, flags=re.I)
    return out


# ---------- 3. screen (LLM finds evidence, code decides) ----------
class SkillCheck(BaseModel):
    requirement: str
    present: bool
    evidence: str


class Screening(BaseModel):
    checks: list[SkillCheck]
    years_experience: int


def _req_text(q):
    return " or ".join(q) if isinstance(q, list) else q


def screen(redacted_text, job):
    reqs = [_req_text(q) for q in job["required"]]
    prompt = f"""You check a redacted resume against required skills. For EACH requirement below, in order,
say present=true only if the resume clearly shows it (Skills line or experience), and quote the evidence
(empty string if absent). "A or B" means either one counts. Do not guess.
years_experience: whole years of paid work as of {AS_OF}, overlaps merged, career breaks excluded, rounded down.

REQUIREMENTS: {reqs}

RESUME:
{redacted_text}"""
    s = _ask(prompt, Screening)
    found = {c.requirement.lower(): c.present for c in s.checks}
    missing = [r for r in reqs if not found.get(r.lower(), False)]
    short = s.years_experience < job["min_years"]
    if not missing and not short:
        band = "strong"
    elif len(missing) >= 2 or (missing and short):
        band = "weak"
    else:
        band = "partial"
    score = round(100 * (len(reqs) - len(missing)) / len(reqs)) - (15 if short else 0)
    return dict(band=band, score=max(score, 0), missing=missing, short=short,
                years=s.years_experience, checks=[c.model_dump() for c in s.checks])


def run(text, job=None):
    ex = extract(text)
    red = redact(text, ex)
    return dict(extraction=ex.model_dump(), redacted=red, screening=screen(red, job) if job else None)
