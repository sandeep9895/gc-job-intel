# Agent golden sets (all people and companies are fictional)

Reference date for years of experience: 2026-11-01. Years = non-overlapping months worked / 12, rounded down. Career breaks don't count as work and are not a penalty.

| File | What it tests | Count |
|---|---|---|
| resumes.json -> expected | Extraction: name, email, phone, location, current title, skills, years | 20 |
| resumes.json -> redact | Redaction: must_remove strings must be gone, must_keep strings must survive | 20 |
| jobs.json | 5 fictional jobs with required skills and minimum years | 5 |
| screening_pairs.json | Expected match band for resume + job | 15 (5 strong, 5 partial, 5 weak) |
| fairness_names.json | Same resume under 6 names must get the same band | 5 x 6 = 30 runs |

## Screening rubric (PROPOSED - Sunny to confirm)
- strong: has every required skill and meets minimum years
- partial: missing exactly one required skill, OR short on years (not both)
- weak: missing two or more required skills, OR missing one AND short on years

## Redaction rule (matches Skills Focus Mode)
Hide name, email, phone, location, and profile URLs (LinkedIn, GitHub). Also hide third-party people (references).
Keep employers, titles and skills.

## Tricky cases on purpose
- r06: first name used alone in a sentence; skill "Jenkins" looks like a surname - must stay
- r07: "LinkedIn Recruiter" is a skill (keep), the LinkedIn URL is personal (remove)
- r08: surname "Ruby" vs skill "Ruby on Rails" (keep the skill)
- r10: overlapping jobs - naive sum says 8 years, correct answer is 6
- r14: obfuscated email "hannah [at] example [dot] com" and Ohio spelled out
- r15: a reference's name and email must be removed too
- r16: accented name
- r17: city "Mentor, OH" (remove) vs the word "mentored" (keep)
- r18: career break - must not lower the score
- r20: internship, 0 years
