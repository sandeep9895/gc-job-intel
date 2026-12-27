"""Plain-code scoring. The model finds evidence; these functions decide, so every number is traceable.

band_and_score() is the same rule as the existing resume agent (fde-field-kit/agent/pipeline.py);
a test checks the two agree. trust_breakdown() is NEW and ILLUSTRATIVE: it shows how an explainable
score can be built from named parts. It is not how Get Connected computes its Trust Score.
"""

ILLUSTRATIVE_NOTE = (
    "Illustrative demonstration of an explainable score built from named parts. "
    "It is not the Get Connected Trust Score and must not be read as one."
)

# Maximum points per component. They add up to 100.
MAX_SKILLS, MAX_EXPERIENCE, MAX_EVIDENCE = 50, 25, 25


def band_and_score(requirements, found, years, min_years):
    """requirements: list[str]; found: {requirement.lower(): bool}. Returns band, score, missing, short."""
    missing = [r for r in requirements if not found.get(r.lower(), False)]
    short = years < min_years
    if not missing and not short:
        band = "strong"
    elif len(missing) >= 2 or (missing and short):
        band = "weak"
    else:
        band = "partial"
    score = round(100 * (len(requirements) - len(missing)) / len(requirements)) - (15 if short else 0)
    return {"band": band, "score": max(score, 0), "missing": missing, "short": short}


def trust_breakdown(checks, requirements, years, min_years):
    """checks: list of dicts with requirement, present, evidence. Returns total and per-part detail."""
    total_reqs = max(len(requirements), 1)
    present = [c for c in checks if c["present"]]
    matched = sum(1 for r in requirements
                  if any(c["present"] and c["requirement"].lower() == r.lower() for c in checks))

    skills_pts = MAX_SKILLS * matched / total_reqs
    if min_years <= 0:
        exp_pts = float(MAX_EXPERIENCE)
        exp_detail = f"{years} years stated; no minimum set, so full points."
    else:
        exp_pts = MAX_EXPERIENCE * min(years / min_years, 1)
        exp_detail = f"{years} years against a minimum of {min_years}."
    quoted = sum(1 for c in present if c["evidence"].strip())
    ev_pts = MAX_EVIDENCE * quoted / len(present) if present else 0.0

    parts = [
        {"name": "skill_coverage", "points": round(skills_pts, 1), "max_points": MAX_SKILLS,
         "detail": f"{matched} of {len(requirements)} required skills found."},
        {"name": "experience", "points": round(exp_pts, 1), "max_points": MAX_EXPERIENCE,
         "detail": exp_detail},
        {"name": "evidence_quoted", "points": round(ev_pts, 1), "max_points": MAX_EVIDENCE,
         "detail": f"{quoted} of {len(present)} matched skills have a quoted line from the resume."},
    ]
    return {
        "illustrative": True,
        "note": ILLUSTRATIVE_NOTE,
        "total": round(sum(p["points"] for p in parts), 1),
        "max_total": MAX_SKILLS + MAX_EXPERIENCE + MAX_EVIDENCE,
        "parts": parts,
    }
