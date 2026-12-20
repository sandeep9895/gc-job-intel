# %% [markdown]
# # Module 8: cleaning the raw LinkedIn postings with Pandas
# Raw CSV in, cleaned DataFrame out, then one BigQuery curated-layer result reproduced and diffed.
# Run order: (1) `bq query` the reference SQL into `bq_aggregates.csv`, (2) set `RAW_CSV`, (3) run this notebook.
# Nothing here writes to BigQuery or changes any cloud resource.

# %%
import os, re, sys
import numpy as np
import pandas as pd

RAW_CSV = os.environ.get("RAW_CSV", "postings.csv")
BQ_REF = os.environ.get("BQ_REF", "bq_aggregates.csv")
OUT_DIR = os.environ.get("OUT_DIR", "out")
os.makedirs(OUT_DIR, exist_ok=True)
print("pandas", pd.__version__, "numpy", np.__version__, "| raw file:", RAW_CSV)

# %% [markdown]
# ## 1. Load and profile

# %%
WANT = ["job_id", "company_name", "title", "description", "location", "formatted_work_type",
        "formatted_experience_level", "remote_allowed", "application_type", "views", "applies",
        "normalized_salary", "min_salary", "med_salary", "max_salary", "pay_period",
        "original_listed_time", "listed_time", "expiry", "closed_time"]
raw = pd.read_csv(RAW_CSV, usecols=lambda c: c in WANT, dtype={"job_id": "string"}, low_memory=False)
missing_cols = [c for c in WANT if c not in raw.columns]
print("rows read:", len(raw), "| columns not in file:", missing_cols or "none")
RAW_ROWS = len(raw)

# keep a hash of the description for near-duplicate detection, then drop the heavy text column
raw["desc_hash"] = pd.util.hash_pandas_object(raw["description"].fillna(""), index=False)
raw = raw.drop(columns=["description"])
profile = pd.DataFrame({"missing": raw.isna().sum(), "missing_pct": (100 * raw.isna().mean()).round(1)})
profile.sort_values("missing_pct", ascending=False)

# %% [markdown]
# ## 2. Parse dates
# The file stores times as epoch milliseconds. Convert to timezone-aware UTC timestamps; unparseable values become NaT, not errors.

# %%
df = raw.copy()
TIME_COLS = {"original_listed_time": "original_listed_at", "listed_time": "listed_at", "expiry": "expires_at", "closed_time": "closed_at"}
for src_col, new_col in TIME_COLS.items():
    df[src_col + "_ms"] = pd.to_numeric(df[src_col], errors="coerce")
    df[new_col] = pd.to_datetime(df[src_col + "_ms"], unit="ms", utc=True, errors="coerce")
print({c: int(df[c].isna().sum()) for c in TIME_COLS.values()}, "NaT counts")
df["listed_date"] = df["listed_at"].dt.date

# %% [markdown]
# ## 3. Strings, remote flag, duplicates
# `job_id` should be unique. Keep the most recently listed row per `job_id` (same rule as the BigQuery curated table), and
# separately count near-duplicates: different `job_id`, same company, title, location and description text.

# %%
for c in ["company_name", "title", "location"]:
    df[c] = df[c].astype("string").str.strip()
df["is_remote"] = df["remote_allowed"].fillna(0).eq(1)

exact_dupe_rows = int(df.duplicated(subset=["job_id"], keep="first").sum())
near_key = ["company_name", "title", "location", "desc_hash"]
df = df.sort_values("listed_time_ms", ascending=False, kind="mergesort").drop_duplicates(subset=["job_id"], keep="first").sort_index()
df["is_near_duplicate"] = df.duplicated(subset=near_key, keep="first")
NEAR_DUPES = int(df["is_near_duplicate"].sum())
print(f"raw rows {RAW_ROWS:,} | repeated job_id rows removed {exact_dupe_rows:,} | cleaned rows {len(df):,}")
print(f"near-duplicates (different job_id, same company/title/location/description): {NEAR_DUPES:,} (flagged, not removed)")

# %% [markdown]
# ## 4. Missing salaries
# `normalized_salary` is often missing. Where the posting gives a min, median or max with a pay period, derive a yearly figure;
# otherwise leave it missing and mark it. Nothing is filled in with an average, because that would invent pay data.

# %%
def b(x):
    """boolean Series with missing values treated as False, as a plain numpy array (np.select needs that)"""
    return pd.Series(x).fillna(False).to_numpy(dtype=bool)


PERIOD_FACTOR = {"HOURLY": 2080, "WEEKLY": 52, "BIWEEKLY": 26, "MONTHLY": 12, "YEARLY": 1}
period = df["pay_period"].astype("string").str.upper().map(PERIOD_FACTOR) if "pay_period" in df else pd.Series(np.nan, index=df.index)
mid = df[[c for c in ["min_salary", "max_salary"] if c in df]].mean(axis=1) if "min_salary" in df else pd.Series(np.nan, index=df.index)
point = df["med_salary"] if "med_salary" in df else pd.Series(np.nan, index=df.index)
base = point.fillna(mid)
derived = base * period
df["salary_annual"] = df["normalized_salary"].fillna(derived)
df["salary_source"] = np.select([df["normalized_salary"].notna(), derived.notna()], ["given", "derived_from_pay_period"], "missing")
print(df["salary_source"].value_counts().to_frame("rows").assign(pct=lambda x: (100 * x.rows / len(df)).round(1)))

# %% [markdown]
# ## 5. Normalize locations
# Classify each location string and split out what can be split safely:
# "City, ST" becomes city and a validated state code; "Texas, United States" is state-level; "... Metropolitan Area",
# "... Bay Area" and similar are metro areas; "United States" alone is country-only. Anything else is left as it is and counted.

# %%
STATE_NAMES = {"Alabama": "AL", "Alaska": "AK", "Arizona": "AZ", "Arkansas": "AR", "California": "CA", "Colorado": "CO",
               "Connecticut": "CT", "Delaware": "DE", "District Of Columbia": "DC", "Florida": "FL", "Georgia": "GA",
               "Hawaii": "HI", "Idaho": "ID", "Illinois": "IL", "Indiana": "IN", "Iowa": "IA", "Kansas": "KS",
               "Kentucky": "KY", "Louisiana": "LA", "Maine": "ME", "Maryland": "MD", "Massachusetts": "MA",
               "Michigan": "MI", "Minnesota": "MN", "Mississippi": "MS", "Missouri": "MO", "Montana": "MT",
               "Nebraska": "NE", "Nevada": "NV", "New Hampshire": "NH", "New Jersey": "NJ", "New Mexico": "NM",
               "New York": "NY", "North Carolina": "NC", "North Dakota": "ND", "Ohio": "OH", "Oklahoma": "OK",
               "Oregon": "OR", "Pennsylvania": "PA", "Rhode Island": "RI", "South Carolina": "SC", "South Dakota": "SD",
               "Tennessee": "TN", "Texas": "TX", "Utah": "UT", "Vermont": "VT", "Virginia": "VA", "Washington": "WA",
               "West Virginia": "WV", "Wisconsin": "WI", "Wyoming": "WY"}
STATES = set(STATE_NAMES.values())
loc = df["location"].str.replace(r"\s+", " ", regex=True).str.strip()
parts = loc.str.extract(r"^(?P<city>.+?),\s*(?P<state>[A-Za-z]{2})$")
state = parts["state"].str.upper()
ok = state.isin(STATES)
name_part = loc.str.extract(r"^(?P<name>[A-Za-z .]+),\s*United States$")["name"].str.title()
state_only = name_part.isin(STATE_NAMES.keys())
metro = loc.str.contains(r"(?:Metropolitan Area|Bay Area|Metroplex|Area)$", regex=True)
df["loc_state"] = state.where(ok).fillna(name_part.map(STATE_NAMES).where(state_only))
df["loc_city"] = parts["city"].str.title().where(ok)
df["location_clean"] = np.where(b(ok), df["loc_city"] + ", " + df["loc_state"], loc)
df["loc_kind"] = np.select([b(ok), b(state_only), b(metro), b(loc.str.casefold().eq("united states")), b(loc.isna())],
                           ["city_state", "state_only", "metro_area", "country_only", "missing"], "other")
print(df["loc_kind"].value_counts().to_frame("rows"))
print("distinct raw locations:", df["location"].nunique(), "-> distinct cleaned:", df["location_clean"].nunique())
print("most common values left as 'other':")
print(df.loc[df["loc_kind"].eq("other"), "location_clean"].value_counts().head(8))

# %% [markdown]
# ## 6. Posting-age features
# `days_open` is whole days between the original listing and the latest listing (truncated, like BigQuery's `TIMESTAMP_DIFF ... DAY`).

# %%
delta_ms = df["listed_time_ms"] - df["original_listed_time_ms"]
df["days_open"] = np.trunc(delta_ms / 86_400_000).astype("Int64")
df["is_reposted"] = df["listed_time_ms"] > df["original_listed_time_ms"]
df["days_to_expiry"] = np.trunc((df["expiry_ms"] - df["listed_time_ms"]) / 86_400_000).astype("Int64")
df["age_bucket"] = np.select([b(df["days_open"].eq(0)), b(df["days_open"].le(7)), b(df["days_open"].le(30))],
                             ["1. Same day", "2. 1-7 days", "3. 8-30 days"], "4. 30+ days")
df.loc[df["days_open"].isna(), "age_bucket"] = pd.NA
df["listed_dow"] = df["listed_at"].dt.day_name()
df["listed_month"] = df["listed_at"].dt.strftime("%Y-%m")
print(df[["days_open", "days_to_expiry"]].describe().round(1))
print(df["age_bucket"].value_counts(dropna=False).sort_index())

# %% [markdown]
# ## 7. Reproduce the BigQuery curated-layer numbers
# The same aggregates the SQL file `bq_reference.sql` computes on `jobs_curated.postings`, plus the apply-rate-by-age table
# (`pipeline/02-warehouse-and-model/03_apply_rate_by_age.sql`), computed here from the Pandas result.

# %%
rows = []
def add(metric, value, key=""):
    rows.append({"metric": metric, "key": key, "value": value})

add("raw_rows", RAW_ROWS)
add("curated_rows", len(df))
add("distinct_company", df["company_name"].nunique())
add("reposted_rows", int(df["is_reposted"].sum()))
add("sum_days_open", int(df["days_open"].sum()))
add("avg_days_open", float(df["days_open"].mean()))
add("remote_rows", int(df["is_remote"].sum()))
for k, v in df["formatted_work_type"].fillna("NULL").value_counts().items():
    add("rows_by_work_type", int(v), k)
for k, v in df["formatted_experience_level"].fillna("NULL").value_counts().items():
    add("rows_by_experience_level", int(v), k)
add("min_listed_date", str(df["listed_date"].min()))
add("max_listed_date", str(df["listed_date"].max()))
add("normalized_salary_rows", int(df["normalized_salary"].notna().sum()))
add("avg_normalized_salary", float(df["normalized_salary"].mean()))
sub = df[df["applies"].notna() & (df["views"] > 0)]
for k, g in sub.groupby("age_bucket"):
    add("apply_n", int(len(g)), k)
    add("apply_avg_views", float(g["views"].mean()), k)
    add("apply_avg_applies", float(g["applies"].mean()), k)
    add("apply_rate_pct", float(100 * g["applies"].sum() / g["views"].sum()), k)
pandas_agg = pd.DataFrame(rows)
pandas_agg.to_csv(os.path.join(OUT_DIR, "pandas_aggregates.csv"), index=False)
pandas_agg[pandas_agg.metric.str.startswith("apply_")].pivot(index="key", columns="metric", values="value").round(1)

# %% [markdown]
# ## 8. Diff against BigQuery

# %%
def same(a, b):
    try:
        fa, fb = float(a), float(b)
        return abs(fa - fb) <= 1e-6 * max(1.0, abs(fa), abs(fb))
    except (TypeError, ValueError):
        return str(a) == str(b)

if not os.path.exists(BQ_REF):
    print(f"{BQ_REF} not found: run the reference query first (see README).")
else:
    ref = pd.read_csv(BQ_REF, dtype=str, keep_default_na=False)
    m = pandas_agg.astype(str).merge(ref.astype(str), on=["metric", "key"], how="outer", suffixes=("_pandas", "_bigquery"), indicator=True)
    m["match"] = [("MATCH" if same(a, b) else "DIFF") if ind == "both" else ("ONLY_" + ("PANDAS" if ind == "left_only" else "BIGQUERY"))
                  for a, b, ind in zip(m["value_pandas"], m["value_bigquery"], m["_merge"])]
    print(m["match"].value_counts().to_string())
    show = m[m["match"] != "MATCH"].drop(columns="_merge")
    print("\nDifferences:" if len(show) else "\nAll aggregates match.")
    if len(show):
        print(show.to_string(index=False))
    m.drop(columns="_merge").to_csv(os.path.join(OUT_DIR, "diff.csv"), index=False)
