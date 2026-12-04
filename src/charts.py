"""Build the interactive Altair charts from the cleaned data.

Every chart has a `boro` parameter (default "All NYC"). The report page
(index.html) has one borough dropdown that updates the parameter on all
of the charts at once. To keep the pages light, the data for each chart is
pre-aggregated per borough, plus an "All NYC" row.

Outputs:
    charts/<name>.json   Vega-Lite spec with the data inlined (used by index.html)
    charts/<name>.png    static preview (README)

    python src/clean.py && python src/charts.py
"""
from pathlib import Path

import altair as alt
import pandas as pd

import theme  # noqa: F401  (registers + enables the dark theme)

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data" / "clean"
OUT = ROOT / "charts"

ALL = "All NYC"
BOROS = ["Manhattan", "Brooklyn", "Queens", "Bronx", "Staten Island"]
GRADES = ["A", "B", "C"]
GRADE_COLORS = ["#34d399", "#fbbf24", "#fb7185"]
PEST_CODES = {"04K", "04L", "04M", "04N"}
SHORT_LABELS = {
    "10F": "Non-food surfaces dirty or unsealed",
    "08A": "Conditions that attract pests",
    "06C": "Food not protected from contamination",
    "10B": "Plumbing / drainage problems",
    "02G": "Cold food held above 41 °F",
    "06D": "Food-contact surface not sanitized",
    "02B": "Hot food held below 140 °F",
    "04L": "Evidence of mice",
    "04N": "Filth flies",
    "04A": "No food-protection certificate on site",
    "10G": "Dishwashing / sanitizing deficient",
    "04H": "Food contaminated or not discarded",
    "04M": "Live roaches",
    "04K": "Evidence of rats",
}

boro = alt.param(name="boro", value=ALL)
in_boro = alt.datum.boro == boro


def with_all(df: pd.DataFrame) -> pd.DataFrame:
    """Duplicate rows under boro='All NYC' so one filter serves every borough."""
    return pd.concat([df, df.assign(boro=ALL)], ignore_index=True)


def zone(score: float) -> str:
    return "A (0–13)" if score <= 13 else ("B (14–27)" if score <= 27 else "C (28+)")


ZONES = ["A (0–13)", "B (14–27)", "C (28+)"]


# ---------------------------------------------------------------- load
insp = pd.read_csv(CLEAN / "inspections.csv", dtype={"camis": str}, parse_dates=["inspection_date"])
latest = pd.read_csv(CLEAN / "restaurants_latest.csv", dtype={"camis": str}, parse_dates=["inspection_date"])
viol = pd.read_csv(CLEAN / "violations.csv", dtype={"camis": str})

initial = insp[(insp["program"] == "Cycle Inspection") & (insp["stage"] == "Initial Inspection")].dropna(subset=["score"])


# ---------------------------------------------------------------- 1. map
def map_chart() -> alt.Chart:
    pts = latest.dropna(subset=["latitude"]).copy()
    pts = pts[pts["latitude"].between(40.4, 41.0) & pts["longitude"].between(-74.3, -73.6)]
    pts = pts.assign(
        latitude=pts["latitude"].round(5),
        longitude=pts["longitude"].round(5),
        date=pts["inspection_date"].dt.strftime("%b %d, %Y"),
        name=pts["dba"].str.title(),
        score=pts["score"].astype("Int64"),
    )[["name", "boro", "cuisine", "grade", "score", "date", "latitude", "longitude"]]
    # Draw C on top of B on top of A so the rare grades stay visible.
    pts = pts.sort_values("grade")

    pick = alt.selection_point(fields=["grade"], bind="legend")
    return (
        alt.Chart(pts)
        .mark_circle(size=9, opacity=0.75)
        .encode(
            longitude="longitude:Q",
            latitude="latitude:Q",
            color=alt.Color("grade:N", title="Latest grade", scale=alt.Scale(domain=GRADES, range=GRADE_COLORS),
                            legend=alt.Legend(orient="top-left", direction="horizontal", symbolSize=120)),
            opacity=alt.when(pick).then(alt.value(0.8)).otherwise(alt.value(0.03)),
            order=alt.Order("grade:N"),
            tooltip=[
                alt.Tooltip("name:N", title="Restaurant"),
                alt.Tooltip("cuisine:N", title="Cuisine"),
                alt.Tooltip("grade:N", title="Grade"),
                alt.Tooltip("score:Q", title="Score"),
                alt.Tooltip("date:N", title="Graded"),
            ],
        )
        .transform_filter((boro == ALL) | in_boro)
        .add_params(boro, pick)
        .project(type="mercator")
        .properties(width=620, height=620, title=alt.Title(
            "Every graded restaurant in New York City",
            subtitle="Each dot is one restaurant's latest letter grade. Click a grade in the legend to isolate it; hover for details.",
        ))
    )


# ---------------------------------------------------------------- 2. funnel
def funnel_chart() -> alt.Chart:
    cyc = insp[insp["program"] == "Cycle Inspection"].sort_values(["camis", "inspection_date"]).copy()
    nxt = cyc.groupby("camis")
    cyc["next_stage"], cyc["next_grade"] = nxt["stage"].shift(-1), nxt["grade"].shift(-1)

    first = initial.assign(outcome=initial["score"].map(zone), step="1. Initial inspection")
    failed = cyc[(cyc["stage"] == "Initial Inspection") & (cyc["score"] >= 14) & (cyc["next_stage"] == "Re-inspection")]
    failed = failed.assign(
        outcome=failed["next_grade"].map({"A": "A (0–13)", "B": "B (14–27)", "C": "C (28+)"}).fillna("Grade pending"),
        step="2. Re-inspection (after scoring 14+)",
    )
    rows = with_all(pd.concat([first, failed])[["boro", "step", "outcome"]])
    agg = rows.groupby(["boro", "step", "outcome"]).size().rename("n").reset_index()
    agg["share"] = agg["n"] / agg.groupby(["boro", "step"])["n"].transform("sum")

    order = ZONES + ["Grade pending"]
    colors = GRADE_COLORS + ["#64748b"]
    base = alt.Chart(agg).transform_filter(in_boro).add_params(boro)
    bars = base.mark_bar(height=34, cornerRadiusEnd=0).encode(
        y=alt.Y("step:N", title=None, axis=alt.Axis(labelLimit=260, labelFontSize=12)),
        x=alt.X("share:Q", title=None, stack="normalize", axis=alt.Axis(format="%", values=[0, .25, .5, .75, 1])),
        color=alt.Color("outcome:N", title="Outcome", scale=alt.Scale(domain=order, range=colors),
                        legend=alt.Legend(orient="bottom", direction="horizontal")),
        order=alt.Order("rank:Q"),
        tooltip=[alt.Tooltip("step:N", title="Step"), alt.Tooltip("outcome:N", title="Outcome"),
                 alt.Tooltip("share:Q", title="Share", format=".1%"), alt.Tooltip("n:Q", title="Inspections", format=",")],
    ).transform_calculate(rank=f"indexof({order}, datum.outcome)")
    labels = base.mark_text(color="#0b0f17", fontWeight=700, fontSize=12).encode(
        y="step:N",
        x=alt.X("mid:Q"),
        text=alt.Text("share:Q", format=".0%"),
    ).transform_calculate(rank=f"indexof({order}, datum.outcome)").transform_window(
        cum="sum(share)", sort=[alt.SortField("rank")], groupby=["step"]
    ).transform_calculate(mid="datum.cum - datum.share / 2").transform_filter("datum.share >= 0.06")
    return (bars + labels).properties(width=620, height=120, title=alt.Title(
        "Only 6 in 10 restaurants earn an A on the first try",
        subtitle="A score of 14+ on an initial inspection isn't graded. The restaurant gets a re-inspection, and most of them pass it.",
    ))


# ---------------------------------------------------------------- 3. score histogram
def score_chart() -> alt.Chart:
    s = initial.assign(score=initial["score"].clip(upper=60).astype(int))
    s["zone"] = s["score"].map(zone)
    agg = with_all(s[["boro", "score", "zone"]]).groupby(["boro", "score", "zone"]).size().rename("n").reset_index()
    agg["share"] = agg["n"] / agg.groupby("boro")["n"].transform("sum")

    agg["x0"], agg["x1"] = agg["score"] - 0.42, agg["score"] + 0.42
    bars = alt.Chart(agg).mark_bar(cornerRadiusEnd=2).encode(
        x=alt.X("x0:Q", title="Initial inspection score (violation points; lower is better; 60 = 60+)",
                scale=alt.Scale(domain=[-1, 61], nice=False), axis=alt.Axis(values=list(range(0, 61, 5)))),
        x2="x1:Q",
        y=alt.Y("share:Q", title="Share of inspections", axis=alt.Axis(format="%")),
        y2=alt.datum(0),
        color=alt.Color("zone:N", title="Grade range", scale=alt.Scale(domain=ZONES, range=GRADE_COLORS),
                        legend=alt.Legend(orient="top-right")),
        tooltip=[alt.Tooltip("score:O", title="Score"), alt.Tooltip("zone:N", title="Range"),
                 alt.Tooltip("share:Q", title="Share", format=".1%"), alt.Tooltip("n:Q", title="Inspections", format=",")],
    ).transform_filter(in_boro).add_params(boro)

    cut = pd.DataFrame({"score": [13.5, 27.5], "label": ["A / B cutoff", "B / C cutoff"]})
    rules = alt.Chart(cut).mark_rule(color="#e5e7eb", strokeDash=[4, 4], opacity=0.6).encode(x="score:Q")
    text = alt.Chart(cut).mark_text(align="left", dx=6, color="#94a3b8", fontSize=11).encode(
        x="score:Q", y=alt.value(12), text="label:N")
    return (bars + rules + text).properties(width=620, height=260, title=alt.Title(
        "The cutoff at 13 points is a cliff",
        subtitle="Initial scores pile up at 12 and 13, the last two scores that still earn an A, then fall off sharply at 14.",
    ))


# ---------------------------------------------------------------- 4. cuisine dumbbell
def cuisine_chart() -> alt.Chart:
    top = latest["cuisine"].value_counts().head(15).index
    first = with_all(initial[initial["cuisine"].isin(top)][["boro", "cuisine", "score"]])
    first = first.groupby(["boro", "cuisine"]).agg(first=("score", lambda s: (s <= 13).mean()), n_first=("score", "size"))
    now = with_all(latest[latest["cuisine"].isin(top)][["boro", "cuisine", "grade"]])
    now = now.groupby(["boro", "cuisine"]).agg(now=("grade", lambda s: (s == "A").mean()), n_now=("grade", "size"))
    d = first.join(now).reset_index()
    d = d[(d["n_first"] >= 30) & (d["n_now"] >= 30)]  # avoid tiny, noisy groups
    d["order"] = d["first"]
    long = d.melt(id_vars=["boro", "cuisine", "n_first", "n_now", "order"], value_vars=["first", "now"],
                  var_name="measure", value_name="rate")
    long["measure"] = long["measure"].map({"first": "A on first inspection", "now": "Displays an A today"})

    y = alt.Y("cuisine:N", title=None, sort=alt.EncodingSortField(field="order", op="max", order="ascending"),
              axis=alt.Axis(labelLimit=200))
    xscale = alt.Scale(domain=[0.3, 1])
    base = alt.Chart(d).transform_filter(in_boro).add_params(boro)
    line = base.mark_rule(color="#334155", strokeWidth=3).encode(
        y=y, x=alt.X("first:Q", scale=xscale, title="Share of restaurants",
                       axis=alt.Axis(format="%", values=[.3, .4, .5, .6, .7, .8, .9, 1])), x2="now:Q")
    dots = alt.Chart(long).mark_circle(size=140, opacity=1).encode(
        y=y,
        x=alt.X("rate:Q", title="Share of restaurants", scale=xscale,
                axis=alt.Axis(format="%", values=[.3, .4, .5, .6, .7, .8, .9, 1])),
        color=alt.Color("measure:N", title=None, scale=alt.Scale(range=["#8b7cff", "#34d399"]),
                        legend=alt.Legend(orient="top", direction="horizontal")),
        tooltip=[alt.Tooltip("cuisine:N", title="Cuisine"), alt.Tooltip("measure:N", title="Measure"),
                 alt.Tooltip("rate:Q", title="Rate", format=".1%")],
    ).transform_filter(in_boro)
    return (line + dots).properties(width=620, height=420, title=alt.Title(
        "Which cuisines need a second chance most?",
        subtitle="Top 15 cuisines by number of restaurants. The longer the bar, the more an A depends on passing a re-inspection.",
    ))


# ---------------------------------------------------------------- 5. violations
def violations_chart() -> alt.Chart:
    n_insp = with_all(viol.drop_duplicates(["camis", "inspection_date"])[["boro"]]).groupby("boro").size()
    top = viol["violation_code"].value_counts().head(12).index
    v = with_all(viol[viol["violation_code"].isin(top)][["boro", "violation_code"]])
    agg = v.groupby(["boro", "violation_code"]).size().rename("n").reset_index()
    agg["share"] = agg["n"] / agg["boro"].map(n_insp)
    agg["label"] = agg["violation_code"].map(SHORT_LABELS)
    agg["type"] = agg["violation_code"].map(lambda c: "Pests (mice, rats, roaches, flies)" if c in PEST_CODES else "Other")

    bars = alt.Chart(agg).mark_bar(height=20).encode(
        y=alt.Y("label:N", title=None, sort=alt.EncodingSortField(field="share", op="max", order="descending"),
                axis=alt.Axis(labelLimit=280)),
        x=alt.X("share:Q", title="Share of inspections citing it", axis=alt.Axis(format="%")),
        color=alt.Color("type:N", title=None, scale=alt.Scale(domain=["Pests (mice, rats, roaches, flies)", "Other"],
                                                            range=["#f472b6", "#475569"]),
                        legend=alt.Legend(orient="bottom", direction="horizontal", labelLimit=320)),
        tooltip=[alt.Tooltip("violation_code:N", title="Code"), alt.Tooltip("label:N", title="Violation"),
                 alt.Tooltip("share:Q", title="Share", format=".1%"), alt.Tooltip("n:Q", title="Times cited", format=",")],
    ).transform_filter(in_boro).add_params(boro)
    text = bars.mark_text(align="left", dx=6, color="#e5e7eb", fontSize=11).encode(
        text=alt.Text("share:Q", format=".0%"), color=alt.value("#e5e7eb"))
    return (bars + text).properties(width=560, height=380, title=alt.Title(
        "The 12 most common violations",
        subtitle="Out of inspections that found at least one violation. Pink bars are pest violations.",
    ))


# ---------------------------------------------------------------- headline numbers
def headline_stats() -> dict:
    cyc = insp[insp["program"] == "Cycle Inspection"].sort_values(["camis", "inspection_date"]).copy()
    nxt = cyc.groupby("camis")
    cyc["next_stage"], cyc["next_grade"] = nxt["stage"].shift(-1), nxt["grade"].shift(-1)
    failed = cyc[(cyc["stage"] == "Initial Inspection") & (cyc["score"] >= 14) & (cyc["next_stage"] == "Re-inspection")]
    mice = viol[viol["violation_code"] == "04L"][["camis", "boro"]].drop_duplicates()
    pests = viol[viol["violation_code"].isin(PEST_CODES)][["camis", "boro"]].drop_duplicates()
    restaurants = insp[["camis", "boro"]].drop_duplicates("camis")

    out = {}
    for b in [ALL] + BOROS:
        pick = (lambda d: d) if b == ALL else (lambda d, b=b: d[d["boro"] == b])
        n_rest = len(pick(restaurants))
        out[b] = {
            "restaurants": int(n_rest),
            "graded": int(len(pick(latest))),
            "a_today": round(float((pick(latest)["grade"] == "A").mean()), 4),
            "a_first": round(float((pick(initial)["score"] <= 13).mean()), 4),
            "reinsp_a": round(float((pick(failed)["next_grade"] == "A").mean()), 4),
            "mice": round(len(pick(mice)) / n_rest, 4),
            "pests": round(len(pick(pests)) / n_rest, 4),
        }
    return out


CHARTS = {
    "map": map_chart,
    "funnel": funnel_chart,
    "scores": score_chart,
    "cuisines": cuisine_chart,
    "violations": violations_chart,
}

if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    alt.data_transformers.disable_max_rows()
    for name, build in CHARTS.items():
        chart = build()
        chart.save(OUT / f"{name}.json")
        chart.save(OUT / f"{name}.png", scale_factor=2)
        print("saved", name, f"{(OUT / f'{name}.json').stat().st_size / 1e6:.1f} MB")
    import json
    stats = headline_stats()
    (OUT / "stats.json").write_text(json.dumps(stats, indent=2))
    print(json.dumps(stats, indent=1))
