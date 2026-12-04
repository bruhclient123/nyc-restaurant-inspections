"""Download the raw data from NYC Open Data.

Dataset: DOHMH New York City Restaurant Inspection Results (43nn-pn8j)
https://data.cityofnewyork.us/Health/DOHMH-New-York-City-Restaurant-Inspection-Results/43nn-pn8j

Pulls every inspection since 2023-01-01 (the dataset keeps roughly the last
three years), selecting only the columns this project uses. The output is
~105 MB, so it isn't committed. Run this script to recreate it.

    python src/download.py
"""
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlretrieve

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "raw" / "nyc_restaurant_inspections.csv"

COLUMNS = [
    "camis", "dba", "boro", "zipcode", "cuisine_description", "inspection_date",
    "violation_code", "violation_description", "critical_flag", "score", "grade",
    "grade_date", "inspection_type", "latitude", "longitude",
]

params = {
    "$select": ",".join(COLUMNS),
    "$where": "inspection_date >= '2023-01-01'",
    "$order": "camis,inspection_date",
    "$limit": 400_000,
}

if __name__ == "__main__":
    OUT.parent.mkdir(parents=True, exist_ok=True)
    url = "https://data.cityofnewyork.us/resource/43nn-pn8j.csv?" + urlencode(params)
    print("Downloading", url)
    urlretrieve(url, OUT)
    print("Saved", OUT)
