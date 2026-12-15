"""Vertex AI custom training job: retrain the ghost-job classifier on the fixed split.
Reads jobs_curated.ghost_training_split (made by ../01_fair_split.sql), trains on is_holdout = FALSE,
scores is_holdout = TRUE, and writes the model plus metrics to AIP_MODEL_DIR."""
import json, os, time
import joblib
import pandas as pd
from google.cloud import bigquery, storage
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import precision_score, recall_score, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from features import CATEGORICAL, FEATURES, LABEL, NUMERIC, prepare

PROJECT = os.environ.get("GCP_PROJECT", "gc-job-intel")
TABLE = f"{PROJECT}.jobs_curated.ghost_training_split"
MODEL_DIR = os.environ["AIP_MODEL_DIR"]          # set by Vertex, a gs:// path


def preprocessor():
    return ColumnTransformer([
        ("num", Pipeline([("impute", SimpleImputer(strategy="mean")), ("scale", StandardScaler())]), NUMERIC),
        ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), CATEGORICAL),
    ])


def evaluate(model, X, y):
    p = model.predict_proba(X)[:, 1]
    pred = p >= 0.5
    return {"roc_auc": float(roc_auc_score(y, p)),
            "precision_at_0.5": float(precision_score(y, pred)),
            "recall_at_0.5": float(recall_score(y, pred))}


def upload(local_path, gs_dir, name):
    bucket, _, prefix = gs_dir.replace("gs://", "").partition("/")
    storage.Client().bucket(bucket).blob(f"{prefix.rstrip('/')}/{name}".lstrip("/")).upload_from_filename(local_path)


df = bigquery.Client(project=PROJECT).query(
    f"SELECT {', '.join(FEATURES)}, {LABEL}, is_holdout FROM `{TABLE}`").to_dataframe()
train, hold = df[~df["is_holdout"]], df[df["is_holdout"]]
print(f"train rows {len(train)}, holdout rows {len(hold)}", flush=True)
Xtr, ytr = prepare(train), train[LABEL].astype(int)
Xho, yho = prepare(hold), hold[LABEL].astype(int)

models = {
    # Same family and settings as the BigQuery ML model: logistic regression, no regularisation, balanced weights.
    "logistic": LogisticRegression(penalty=None, class_weight="balanced", max_iter=3000),
    # Extra data point: a gradient-boosted tree model on the same features.
    "hgb": HistGradientBoostingClassifier(class_weight="balanced", random_state=0),
}
metrics = {"train_rows": len(train), "holdout_rows": len(hold), "sklearn_models": {}}
for name, clf in models.items():
    pipe = Pipeline([("prep", preprocessor()), ("clf", clf)])
    t0 = time.time()
    pipe.fit(Xtr, ytr)
    m = evaluate(pipe, Xho, yho)
    m["fit_seconds"] = round(time.time() - t0, 1)
    metrics["sklearn_models"][name] = m
    print(name, json.dumps(m), flush=True)
    fname = "model.joblib" if name == "logistic" else f"model_{name}.joblib"   # serving loads model.joblib
    joblib.dump(pipe, f"/tmp/{fname}")
    upload(f"/tmp/{fname}", MODEL_DIR, fname)

with open("/tmp/metrics.json", "w") as f:
    json.dump(metrics, f, indent=2)
upload("/tmp/metrics.json", MODEL_DIR, "metrics.json")
print("done; artifacts in", MODEL_DIR, flush=True)
