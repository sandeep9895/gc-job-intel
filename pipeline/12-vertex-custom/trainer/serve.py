"""Prediction server for a Vertex AI endpoint. Accepts {"instances": [{feature: value, ...}, ...]}
and returns {"predictions": [probability_of_stale, ...]}. Missing or null features are allowed."""
import os, tempfile
import joblib
import pandas as pd
from flask import Flask, jsonify, request
from google.cloud import storage

from features import prepare

app = Flask(__name__)
_model = None


def model():
    global _model
    if _model is None:
        uri = os.environ["AIP_STORAGE_URI"]            # gs:// folder holding model.joblib, set by Vertex
        bucket, _, prefix = uri.replace("gs://", "").partition("/")
        local = os.path.join(tempfile.mkdtemp(), "model.joblib")
        storage.Client().bucket(bucket).blob(f"{prefix.rstrip('/')}/model.joblib").download_to_filename(local)
        _model = joblib.load(local)
    return _model


@app.route(os.environ.get("AIP_HEALTH_ROUTE", "/health"))
def health():
    model()
    return "ok", 200


@app.route(os.environ.get("AIP_PREDICT_ROUTE", "/predict"), methods=["POST"])
def predict():
    instances = request.get_json(force=True)["instances"]
    X = prepare(pd.DataFrame(instances))
    return jsonify({"predictions": model().predict_proba(X)[:, 1].tolist()})
