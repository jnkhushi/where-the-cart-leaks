"""Read the published results and the small filter tables. No raw events, no user IDs."""
import json
from dataclasses import dataclass

import pandas as pd
import streamlit as st

from cartleaks import config as c, stats

DIMS = ["span", "main_category", "price_band", "brand_tier", "user_type"]
TABLES = ["filters", "daily", "products", "returns", "carts", "buying_days"]
MIN_CARTS = 100  # below this a rate is not shown


@st.cache_data(show_spinner="Loading results…")
def results():
    return json.loads((c.REPORTS / "results.json").read_text(encoding="utf-8"))


@st.cache_data(show_spinner="Loading results…")
def table(name):
    return pd.read_parquet(c.APP_DATA / f"{name}.parquet")


@st.cache_data(show_spinner=False)
def coverage():
    return pd.read_csv(c.REPORTS / "tableau" / "daily.csv", parse_dates=["day"])


@st.cache_data(show_spinner=False)
def _lookup():
    return table("filters").set_index(DIMS).to_dict("index")


@st.cache_data(show_spinner=False)
def _published():
    return {(s["dimension"], s["segment"]): (s["lo"], s["hi"]) for s in results()["segments"]}


@st.cache_resource
def _loaded():
    return {"files": None}


def _refresh():
    """Drop cached data when a results file has changed, so an update on a running server never mixes new pages with old results."""
    paths = [c.REPORTS / "results.json", c.REPORTS / "tableau" / "daily.csv", *(c.APP_DATA / f"{name}.parquet" for name in TABLES)]
    files = [(str(p), p.stat().st_mtime_ns, p.stat().st_size) for p in paths]
    if _loaded()["files"] != files:
        st.cache_data.clear()
        _loaded()["files"] = files


def ready():
    """Stop with a helpful message if the results are missing."""
    try:
        _refresh()
        results()
        coverage()
        for name in TABLES:
            table(name)
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        st.error("The results files are missing or incomplete. Run `python run_all.py --skip-build` to rebuild them, then reload this page.")
        st.stop()


@dataclass
class Step:
    """One selection: how much was viewed, carted and bought, and the completion rate with its 95% interval."""
    viewed: int
    carted: int
    bought: int
    shoppers: int
    rate: float
    lo: float
    hi: float

    @property
    def enough(self):
        return self.carted >= MIN_CARTS


def select(unit="products", **on):
    """Exact totals for a selection such as select(price_band='1. Under 50'). `unit` is 'products' or 'shoppers'."""
    row = _lookup().get(tuple(on.get(d) or "All" for d in DIMS))
    if row is None or not row["carted"]:
        return Step(row["viewed"] if row else 0, 0, 0, 0, 0.0, 0.0, 0.0)
    if unit == "shoppers":  # one row per person, so the ordinary interval for a share applies
        n, k = row["shoppers"], row["buyers"]
        return Step(row["viewers"], n, k, n, *stats.clustered_ratio(k, n, k, k, n))
    rate, lo, hi = stats.clustered_ratio(row["bought"], row["carted"], row["bb"], row["bc"], row["cc"])
    named = [(d, v) for d, v in on.items() if v and v != "All"]
    if len(named) == 1:  # a published segment: show the published bootstrap interval
        lo, hi = _published().get(named[0], (lo, hi))
    return Step(row["viewed"], row["carted"], row["bought"], row["shoppers"], rate, lo, hi)


@st.cache_data(show_spinner=False)
def categories():
    """Categories with a published rate (at least 1,000 carted products), largest first."""
    s = pd.DataFrame(results()["segments"])
    return s[s.dimension == "main_category"].sort_values("n_carted", ascending=False).segment.tolist()


def daily(**on):
    d = table("daily")
    for k, v in on.items():
        if k == "span" and v:
            first, last = {"8-13 Nov": (8, 13), "18-23 Nov": (18, 23), "24-30 Nov": (24, 30)}[v]
            d = d[d.day.dt.day.between(first, last)]
        elif v:
            d = d[d[k] == v]
    return d.groupby("day", as_index=False)[["carted", "bought"]].sum()


def keep(frame, **on):
    for k, v in on.items():
        if v is not None:
            frame = frame[frame[k] == v]
    return frame


def sql(file, name):
    """One named block of a SQL file, exactly as it runs."""
    for part in (c.SQL_DIR / file).read_text(encoding="utf-8").split("-- name:")[1:]:
        title, body = part.split("\n", 1)
        if title.strip() == name:
            return body.strip()
    raise KeyError(name)
