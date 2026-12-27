"""Builds eval/golden.jsonl from the Module 7 data (pipeline/13-genai-eval).

Each row: id, resume, job_description, required (list), min_years, expected_skills (list), label (S/P/W).
- resume, job_description and the pair ids come from pairs.csv: 30 FICTIONAL pairs written by Claude.
- label is Sunny's blind label from labels_sunny.csv (the reference).
- required and min_years were drafted by Claude from each job description's "Must have" sentence, one list per job.
- expected_skills were drafted by Claude from each resume: tools, technologies, licenses and named professional
  skills the resume states. They are a DRAFT: Sunny should spot-check a sample before the numbers are quoted.
Run from the repo root:  python -m eval.make_golden
"""
import csv
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "pipeline", "13-genai-eval")
OUT = os.path.join(ROOT, "eval", "golden.jsonl")

# job title (text before the first period of the job description) -> (required, min_years)
JOBS = {
    "Data Engineer": (["Python", "SQL", "Airflow or a similar scheduler", "a cloud warehouse such as BigQuery", "building data pipelines"], 3),
    "Credit Risk Analyst": (["credit risk", "SQL", "SAS or Python", "building risk reports for senior managers"], 3),
    "AML Compliance Analyst": (["anti-money-laundering transaction monitoring", "writing suspicious activity reports", "KYC procedures"], 3),
    "Senior AML Compliance Analyst": (["anti-money-laundering", "transaction monitoring", "leading investigations", "mentoring junior analysts"], 5),
    "Assistant Branch Manager at a retail bank": (["retail banking", "coaching tellers", "resolving customer escalations", "cash-handling controls"], 3),
    "Backend Engineer (Java)": (["Java", "Spring Boot", "REST APIs", "AWS"], 3),
    "Backend Engineer (Python)": (["Python", "Django or Flask", "REST APIs", "PostgreSQL"], 3),
    "Data Scientist": (["Python", "machine learning (scikit-learn or similar)", "SQL", "designing and reading A/B tests"], 2),
    "Machine Learning Engineer": (["Python", "deploying models to production with Docker and Kubernetes", "monitoring model performance"], 3),
    "ICU Registered Nurse": (["active RN license", "ICU experience", "ventilator and critical-care monitoring"], 3),
    "Customer Support Team Lead": (["customer support", "leading a team", "Zendesk or similar", "handling escalations", "coaching agents"], 3),
    "Marketing Analyst": (["marketing analytics", "Google Analytics 4", "SQL", "dashboards in Looker or Tableau"], 2),
    "Marketing Analytics Manager": (["marketing analytics", "managing analysts", "SQL", "experiment design", "budget ownership"], 5),
    "Model Validation Analyst at a bank": (["model validation", "Python", "statistics", "SR 11-7 model risk guidance"], 3),
    "Bank Call Center Representative": (["customer service", "phone-based support", "accurate cash and account handling"], 1),
    "Data Analyst": (["SQL", "Tableau or Power BI", "Python or R for analysis", "communicating findings to non-technical stakeholders"], 2),
    "Senior Data Engineer": (["data engineering", "Spark", "Kafka", "Airflow", "designing pipelines that process terabytes daily"], 5),
    "Medical-Surgical Registered Nurse": (["active RN license", "hospital nursing", "electronic charting"], 1),
    "Branch Manager at a retail bank": (["retail banking", "managing staff", "branch P&L", "regulatory compliance"], 5),
    "Retail Pharmacist": (["active pharmacist license", "dispensing experience", "patient counseling"], 2),
    "Staff Software Engineer": (["software engineering", "system design for large distributed systems", "technical leadership across teams"], 8),
}

# candidate name (text before the first comma of the resume) -> expected skills (DRAFT, see module docstring)
SKILLS = {
    "Priya Nair": ["Python", "Airflow", "BigQuery", "SQL", "dbt"],
    "Daniel Okafor": ["SQL", "SAS", "loss forecasting", "delinquency trend analysis"],
    "Hannah Weiss": ["transaction monitoring", "suspicious activity reports", "KYC"],
    "Robert Castillo": ["cash-handling audits"],
    "Ananya Rao": ["Java", "Spring Boot", "REST APIs", "AWS", "ECS", "RDS", "Kafka"],
    "Tom Eriksen": ["Python", "scikit-learn", "gradient boosting", "SQL", "A/B testing"],
    "Grace Mbeki": ["RN license", "ventilator management", "hemodynamic monitoring"],
    "Luis Ortega": ["Zendesk", "escalation handling", "agent coaching", "team leadership"],
    "Mei Lin": ["GA4", "SQL", "Looker", "attribution"],
    "Samuel Boateng": ["Python", "PostgreSQL"],
    "Kavya Iyer": ["SQL", "Tableau", "Python", "pandas", "BigQuery"],
    "Ben Hartley": ["Java", "Spring Boot", "REST APIs", "AWS", "Python"],
    "Nia Walker": ["customer due diligence", "KYC", "transaction monitoring", "suspicious activity reports"],
    "Elena Petrov": ["RN license", "electronic charting"],
    "Omar Haddad": ["GA4", "SQL", "Looker", "attribution modeling"],
    "Julia Novak": ["SQL", "SAS", "loss forecasting"],
    "Chris Dalton": ["Zendesk"],
    "Sofia Marin": ["Python", "scikit-learn", "XGBoost", "SQL"],
    "Keith Anderson": ["SQL", "Python", "Spark", "Kafka", "Airflow", "AWS", "GCP", "Snowflake", "dbt", "Docker",
                       "Kubernetes", "Terraform", "React", "Java", "Scala", "Hadoop", "Tableau"],
    "Aisha Rahman": ["cash handling"],
    "Victor Lang": ["Java", "Spring", "AWS", "Kafka"],
    "Marta Silva": ["food-cost control", "supplier negotiation"],
    "Jonas Weber": ["Python", "Airflow", "BigQuery", "Spark"],
    "Hye-jin Park": ["Python", "machine learning", "SQL", "experiment analysis"],
    "Tyler Brooks": ["Python", "Java"],
    "Rashid Ali": ["commercial driver license", "route planning"],
    "Diane Foster": ["GAAP", "Excel", "pivot tables", "QuickBooks"],
    "Imani Clarke": ["SQL", "Tableau", "Python"],
    "Paolo Rossi": ["Excel", "macros"],
    "Jordan Reyes": ["register operation", "stocking shelves"],
}


def build():
    pairs = list(csv.DictReader(open(os.path.join(SRC, "pairs.csv"), encoding="utf-8")))
    labels = {r["id"]: r["label"] for r in csv.DictReader(open(os.path.join(SRC, "labels_sunny.csv"), encoding="utf-8"))}
    rows = []
    for p in pairs:
        title = p["jd"].split(".")[0]
        name = p["resume"].split(",")[0]
        required, min_years = JOBS[title]
        rows.append({"id": p["id"], "resume": p["resume"], "job_description": p["jd"], "required": required,
                     "min_years": min_years, "expected_skills": SKILLS[name], "label": labels[p["id"]]})
    assert len(rows) == 30 and set(SKILLS) == {r["resume"].split(",")[0] for r in rows}
    assert {r["label"] for r in rows} <= {"S", "P", "W"}
    return rows


if __name__ == "__main__":
    rows = build()
    with open(OUT, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    from collections import Counter
    print("wrote", OUT, len(rows), "pairs; labels", dict(Counter(r["label"] for r in rows)))
