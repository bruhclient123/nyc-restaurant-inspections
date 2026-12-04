# Behind the Letter Grade: NYC Restaurant Inspections

**[Read the interactive report →](https://bruhclient123.github.io/nyc-restaurant-inspections/)**

Nine in ten New York City restaurants display an **A**, but only six in ten earn one on their **first** inspection. This project analyzes **90,219 health inspections** of **27,135 restaurants** (Jan 2023 – Dec 2026) from NYC Open Data to show how the letter-grade system works and where restaurants fall short.

![Funnel: initial inspection vs re-inspection outcomes](charts/funnel.png)

## Key findings

| | All NYC |
|---|---|
| Restaurants displaying an A today | **89.5%** (21,936 of 24,513 graded) |
| Initial inspections scoring in the A range (0–13) | **60.1%** (of 45,510) |
| Re-inspections ending in an A, after a failing (14+) first visit | **62.7%** |
| Restaurants cited for **mice** at least once | **30.3%** |
| Restaurants cited for any pest (mice, rats, roaches, flies) | **53.1%** |

1. **The second chance explains the A's.** A score of 14+ on an initial inspection isn't graded. The restaurant is re-inspected (a median of 120 days later in this data), and most of them pass.
2. **Scores pile up right at the cutoff.** Initial scores of 12 and 13, the last two that earn an A, make up 22.8% of all initial inspections. A score of 14 makes up just 0.5%.
3. **Cuisines start in different places.** Fewer than half of Caribbean (45%), Latin American (48%) and Chinese (49%) restaurants score an A on the first try, but more than 80% of each display an A today.
4. **Pests are among the most common problems.** "Conditions that attract pests" is the second most common violation, cited in 31% of inspections that found any violation.

| | |
|---|---|
| ![Score distribution](charts/scores.png) | ![Cuisines](charts/cuisines.png) |
| ![Violations](charts/violations.png) | ![Map](charts/map.png) |

## How it's built

```
src/download.py   pull the raw data from the NYC Open Data API (Socrata SoQL)
src/clean.py      raw violation rows → inspections → latest grade per restaurant
src/charts.py     five Vega-Altair charts + headline stats, pre-aggregated per borough
index.html        the report page: one set of borough buttons drives every chart via a shared Vega parameter
```

**Data cleaning.** The raw file has **one row per violation**, so an inspection with 6 violations appears 6 times with the same score. I collapsed the rows to one per inspection, keyed on restaurant ID, date and inspection type, and checked that the score never varies within an inspection. I also removed placeholder records (borough "0", coordinates of 0,0) and took each restaurant's most recent A/B/C grade. Pending grades (N, Z, P) are excluded.

**Interactivity.** Every chart has a `boro` parameter. The page sets it on all five charts at once, so one click filters the map, funnel, histogram, cuisine dumbbell, violations and headline numbers together. The map also has a legend-bound selection for isolating a grade.

## Run it

```bash
pip install -r requirements.txt
python src/download.py   # ~105 MB, not committed
python src/clean.py      # writes data/clean/
python src/charts.py     # writes charts/*.json, *.png, stats.json
```

The cleaned tables in `data/clean/` are committed, so `src/charts.py` runs without downloading anything.

## Data

[DOHMH New York City Restaurant Inspection Results](https://data.cityofnewyork.us/Health/DOHMH-New-York-City-Restaurant-Inspection-Results/43nn-pn8j), NYC Department of Health and Mental Hygiene, via NYC Open Data. Pulled Dec 3, 2026.

---

By **Elhadji Keita**, CS @ CUNY Hunter College '27 · CUNY Tech Prep Data Science Fellow · [Portfolio](https://bruhclient123.github.io/)
