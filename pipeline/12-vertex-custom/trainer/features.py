"""Feature preparation shared by training and serving, so both turn raw rows into model input the same way.
Same leak-free features as BigQuery ML (see ../../02-warehouse-and-model/07_create_ghost_training.sql)."""
import pandas as pd

NUMERIC = ["description_length", "company_other_postings", "company_stale_rate_loo"]
# BigQuery ML treats BOOL and STRING features as categories, so they are treated the same way here.
CATEGORICAL = ["experience_level", "work_type", "application_type",
               "is_remote", "has_salary", "is_senior_title"]
FEATURES = NUMERIC + CATEGORICAL
LABEL = "is_stale"


def _col(df, name):
    return df[name] if name in df.columns else pd.Series([None] * len(df), index=df.index)


def prepare(df):
    """Raw rows (a DataFrame, possibly with missing columns or None values) -> model input."""
    out = pd.DataFrame(index=df.index)
    for c in NUMERIC:
        out[c] = pd.to_numeric(_col(df, c), errors="coerce")       # None -> NaN, imputed later
    for c in CATEGORICAL:
        out[c] = _col(df, c).map(lambda v: "NULL" if pd.isna(v) else str(v))
    return out[FEATURES]
