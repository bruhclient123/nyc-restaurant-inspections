"""Clean the raw inspection data into analysis-ready tables.

The raw file has ONE ROW PER VIOLATION, not per inspection. An inspection
with 6 violations shows up as 6 rows that share the same score and grade.
This script:

1. Parses dates and drops placeholder records (borough "0", no inspection yet).
2. Collapses violation rows into one row per inspection
   (restaurant + date + inspection type), counting violations and critical ones.
3. Finds each restaurant's most recent letter grade (A/B/C).
4. Keeps one row per unique violation per inspection, for violation counts.

Outputs (data/clean/):
    inspections.csv         one row per inspection
    restaurants_latest.csv  one row per restaurant: latest A/B/C grade + location
    violations.csv          one row per violation cited (code, inspection, borough)
    violation_codes.csv     violation code -> description lookup

    python src/clean.py
"""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "nyc_restaurant_inspections.csv"
CLEAN = ROOT / "data" / "clean"

BOROS = ["Manhattan", "Brooklyn", "Queens", "Bronx", "Staten Island"]
KEY = ["camis", "inspection_date", "inspection_type"]


def load_raw() -> pd.DataFrame:
    df = pd.read_csv(RAW, dtype={"camis": str, "zipcode": str, "violation_code": str})
    df["inspection_date"] = pd.to_datetime(df["inspection_date"])
    df["grade_date"] = pd.to_datetime(df["grade_date"])
    for col in ["latitude", "longitude"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    # Location 0,0 is a placeholder for "unknown", not a point in the ocean.
    df.loc[(df["latitude"] == 0) | (df["longitude"] == 0), ["latitude", "longitude"]] = pd.NA
    df = df[df["boro"].isin(BOROS)]
    df = df[df["inspection_type"].notna()]
    return df


def build_inspections(df: pd.DataFrame) -> pd.DataFrame:
    insp = (
        df.groupby(KEY)
        .agg(
            dba=("dba", "first"),
            boro=("boro", "first"),
            cuisine=("cuisine_description", "first"),
            score=("score", "first"),
            grade=("grade", "first"),
            n_violations=("violation_code", "nunique"),
            n_critical=("critical_flag", lambda s: int((s == "Critical").sum())),
        )
        .reset_index()
        .sort_values(["camis", "inspection_date"])
    )
    insp["program"] = insp["inspection_type"].str.split(" / ").str[0]
    insp["stage"] = insp["inspection_type"].str.split(" / ").str[1]
    return insp


def build_latest(insp: pd.DataFrame, df: pd.DataFrame) -> pd.DataFrame:
    graded = insp[insp["grade"].isin(["A", "B", "C"])]
    latest = graded.sort_values("inspection_date").groupby("camis").tail(1)
    loc = df.dropna(subset=["latitude"]).groupby("camis")[["latitude", "longitude"]].last()
    latest = latest.join(loc, on="camis")
    return latest[
        ["camis", "dba", "boro", "cuisine", "grade", "score", "inspection_date", "latitude", "longitude"]
    ].reset_index(drop=True)


def build_violations(df: pd.DataFrame) -> pd.DataFrame:
    v = df.dropna(subset=["violation_code"]).drop_duplicates(KEY + ["violation_code"])
    return v[["camis", "inspection_date", "boro", "violation_code", "critical_flag"]]


def build_codes(df: pd.DataFrame) -> pd.DataFrame:
    """Lookup table: violation code -> description (most recent wording)."""
    v = df.dropna(subset=["violation_code"]).sort_values("inspection_date")
    return v.groupby("violation_code")["violation_description"].last().reset_index()


if __name__ == "__main__":
    CLEAN.mkdir(parents=True, exist_ok=True)
    raw = load_raw()
    inspections = build_inspections(raw)
    latest = build_latest(inspections, raw)
    violations = build_violations(raw)

    inspections.to_csv(CLEAN / "inspections.csv", index=False)
    latest.to_csv(CLEAN / "restaurants_latest.csv", index=False)
    violations.to_csv(CLEAN / "violations.csv", index=False)
    build_codes(raw).to_csv(CLEAN / "violation_codes.csv", index=False)

    print(f"raw violation rows : {len(raw):>8,}")
    print(f"inspections        : {len(inspections):>8,}")
    print(f"restaurants        : {inspections['camis'].nunique():>8,}")
    print(f"graded restaurants : {len(latest):>8,}")
    print(f"violations cited   : {len(violations):>8,}")
