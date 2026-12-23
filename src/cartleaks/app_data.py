"""Write the small tables the Streamlit app reads, and check them against the published results.

python src/cartleaks/app_data.py      needs data/cartleaks.duckdb from run_all.py
"""
import itertools
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cartleaks import config as c, db  # noqa: E402

FILE = "08_app_extracts.sql"
DIMS = ["span", "main_category", "price_band", "brand_tier", "user_type"]
SUMS = ["viewers", "shoppers", "buyers", "viewed", "carted", "bought", "bb", "bc", "cc"]


def filter_table(con, build_users):
    """Totals for every combination of filters, 'All' included. Users are split into eight groups to keep memory low.

    bb, bc and cc are sums over users of bought x bought, bought x carted and carted x carted.
    They give an interval that allows for one user carting many products (stats.clustered_ratio).
    """
    parts = []
    for bucket in range(db.BUCKETS):
        con.execute(build_users, {"b": bucket})
        for k in range(len(DIMS) + 1):
            for on in itertools.combinations(DIMS, k):
                keys = "".join(f"{d}, " for d in on)
                labels = ", ".join(d if d in on else f"'All' AS {d}" for d in DIMS)
                parts.append(con.execute(f"""
                    SELECT {labels}, COUNT(*) FILTER (WHERE v > 0) AS viewers, COUNT(*) FILTER (WHERE c > 0) AS shoppers,
                           COUNT(*) FILTER (WHERE b > 0) AS buyers, SUM(v) AS viewed, SUM(c) AS carted, SUM(b) AS bought,
                           SUM(b * b) AS bb, SUM(b * c) AS bc, SUM(c * c) AS cc
                    FROM (SELECT {keys} user_id, SUM(v) AS v, SUM(c) AS c, SUM(b) AS b FROM app_users GROUP BY {keys} user_id)
                    GROUP BY {keys[:-2] or "ALL"}""").df())
    out = pd.concat(parts).groupby(DIMS, as_index=False)[SUMS].sum()
    return out[out.viewed > 0].astype({s: np.int64 for s in SUMS}).reset_index(drop=True)


def check(t, results):
    """Stop if any table disagrees with reports/results.json."""
    f = t["filters"].set_index(DIMS)
    pick = lambda **on: f.loc[tuple(on.get(d, "All") for d in DIMS)]
    for s in results["segments"]:
        r = pick(**{s["dimension"]: s["segment"]})
        assert (r.viewed, r.carted, r.bought, r.shoppers) == (s["n_viewed"], s["n_carted"], s["n_bought"], s["users"]), s["segment"]
    user = next(x for x in results["conversion"] if x["period"] == "clean" and x["unit"] == "user")
    total = pick()
    assert (total.viewers, total.shoppers, total.buyers) == (user["viewers"], user["carters"], user["bought_after_cart"])
    assert (t["daily"].viewed.sum(), t["daily"].carted.sum(), t["daily"].bought.sum()) == (total.viewed, total.carted, total.bought)
    o, r = results["return_opportunity"][0], t["returns"]
    back = r[r.hours_to_return.notna()]
    assert (r.shoppers.sum(), back.shoppers.sum(), back.bought_after.sum()) == (o["stalled_users"], o["returned_users"], o["recovered_users"])
    for a in results["abandoned_value"]:
        k = t["carts"][t["carts"].outcome == a["outcome"]]
        assert k.carts.sum() == a["carts"] and abs(k.value.sum() - a["value"]) < 0.01
    five = t["carts"][t["carts"].five_minutes == 0].carts.sum()
    assert five == results["time_to_purchase"][0]["bought_by_then"]
    assert t["buying_days"].buyers.sum() == sum(k["first_time_buyers"] for k in results["cohorts"])


def build():
    con = db.open_db(read_only=True)
    sql = {label.split(" (")[0]: text for label, text in db.blocks(FILE)}
    tables = {name: con.execute(sql[name]).df() for name in ("daily", "products", "returns", "carts", "buying_days")}
    tables["returns"]["hours_to_return"] = tables["returns"].hours_to_return.astype("Int32")
    tables["carts"]["five_minutes"] = tables["carts"].five_minutes.astype("Int32")
    tables["filters"] = filter_table(con, sql["app_users"])
    con.close()
    check(tables, json.loads((c.REPORTS / "results.json").read_text(encoding="utf-8")))
    c.APP_DATA.mkdir(exist_ok=True)
    for name, t in tables.items():
        t.to_parquet(c.APP_DATA / f"{name}.parquet", index=False, compression="zstd")
        print(f"{name}: {len(t):,} rows, {(c.APP_DATA / f'{name}.parquet').stat().st_size / 1024:.0f} KB", flush=True)


if __name__ == "__main__":
    build()
