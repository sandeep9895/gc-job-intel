"""Rule-based skill finder used when the model fails. Small on purpose: a safety net, not a rival."""
import re

KNOWN = [
    "Python", "SQL", "BigQuery", "Pub/Sub", "Dataflow", "Apache Beam", "Airflow", "Cloud Composer",
    "Spark", "Dataproc", "Bigtable", "Vertex AI", "Gemini", "Terraform", "Docker", "Kubernetes",
    "FastAPI", "Pandas", "NumPy", "scikit-learn", "TensorFlow", "PyTorch", "Java", "Go", "R",
    "Tableau", "Looker", "dbt", "Kafka", "Git", "GitHub Actions", "Cloud Storage", "Cloud Run",
]


def find_skills(text):
    out = []
    for skill in KNOWN:
        if re.search(rf"(?<![\w+#]){re.escape(skill)}(?![\w+#])", text, flags=re.I):
            out.append(skill)
    return out
