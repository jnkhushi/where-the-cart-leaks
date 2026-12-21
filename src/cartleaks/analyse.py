"""Turn the SQL results into estimates: intervals, decomposition, sizing and power. Writes reports/results.json."""
import json

import pandas as pd

from . import config as c, db, stats

RECOVERY = [0.01, 0.05, 0.10, 0.15]  # scenarios, not measurements
CART_DAYS = 6                        # 18-23 November


def records(df):
    """Rows as plain values; missing numbers become null and dates become text."""
    out = []
    for row in df.to_dict("records"):
        out.append({k: None if pd.isna(v) else str(v)[:10] if hasattr(v, "year") else v.item() if hasattr(v, "item") else v
                    for k, v in row.items()})
    return out


def segment_table(funnel, cells):
    """SQL point estimates joined to user-level bootstrap intervals."""
    est, draws = stats.segment_rates(cells[cells.carts > 0], ["dimension", "segment"], "buys", "carts")
    out = funnel.merge(est[["dimension", "segment", "users", "rate", "lo", "hi"]], on=["dimension", "segment"])
    return out, draws


def gaps(draws):
    """The comparisons the hypotheses are about, with intervals for the difference."""
    rows = []
    for name, a, b in [("Bought before minus visited, never bought", ("user_type", "Bought before"), ("user_type", "Visited before")),
                       ("New minus visited, never bought", ("user_type", "New"), ("user_type", "Visited before")),
                       ("500 and over minus under 50", ("price_band", "5. 500 and over"), ("price_band", "1. Under 50")),
                       ("Other brands minus no brand recorded", ("brand_tier", "Other brands"), ("brand_tier", "No brand recorded"))]:
        d = draws[a] - draws[b]
        lo, hi = stats.percentile_ci(d)
        rows.append(dict(comparison=name, difference=float(d.mean()), lo=lo, hi=hi))
    return rows


def brand_gap(d):
    """Named brands minus no recorded brand, raw and weighted to the same category mix."""
    g = d.groupby(["main_category", "no_brand"])[["carted", "bought"]].sum().unstack().dropna()
    raw = d.groupby("no_brand")[["carted", "bought"]].sum()
    rate, w = g.bought / g.carted, g.carted.sum(axis=1)
    return dict(raw=float(raw.bought[False] / raw.carted[False] - raw.bought[True] / raw.carted[True]),
                adjusted=float(((rate[False] - rate[True]) * w).sum() / w.sum()))


def scenarios(o):
    """Users who came back and did not buy x recovery rate x average price of the purchases that do happen."""
    left = o.returned_users - o.recovered_users
    weekly = 7 / CART_DAYS
    return [dict(recovery=r, extra_buyers_per_week=left * r * weekly, value_per_week=left * r * weekly * o.average_recovered_price,
                 implied_relative_lift=left * r / o.recovered_users) for r in RECOVERY]


def experiment(o):
    base, weekly = o.recovery_rate_among_returners, o.returned_users * 7 / CART_DAYS
    sizes = [dict(relative_lift=x, n_per_arm=stats.n_per_arm(base, x), weeks_of_traffic=2 * stats.n_per_arm(base, x) / weekly) for x in (0.03, 0.05, 0.10)]
    return dict(baseline=base, eligible_per_week=weekly, sizes=sizes, n_per_arm_5pct=sizes[1]["n_per_arm"])


def main(sql):
    """`sql` maps file name to {block: DataFrame}."""
    seg, draws = segment_table(sql["03"]["segment_funnel"], sql["03"]["user_cells"])
    month = sql["06"]["month_segment"]
    key = month.main_category + " | " + month.price_band
    split = {m: month[month.month == m].assign(seg=key) for m in ("october", "november")}
    parts, totals = stats.decompose(split["october"], split["november"], "seg", "bought", "viewed")
    parts[["main_category", "price_band"]] = parts.seg.str.split(" | ", regex=False, expand=True)
    o = sql["04"]["return_opportunity"].set_index("user_group").loc["All"]
    results = dict(
        seed=c.SEED, n_boot=c.N_BOOT,
        quality={k: records(v) for k, v in sql["dq"].items() if k != "cart_coverage_by_day"},
        strict_funnel=records(sql["02"]["strict_funnel"]), conversion=records(sql["01"]["user_and_session_conversion"]),
        segments=records(seg), gaps=gaps(draws), price_within_category=records(sql["03"]["price_within_category"]),
        user_type_within_category=records(sql["03"]["user_type_within_category"]),
        **{k: records(sql["04"][k]) for k in ("time_to_purchase", "median_time", "abandoned_value", "abandoned_by_price", "return_opportunity")},
        cohorts=records(sql["05"]["repeat_rate_30d"]), decomposition=dict(totals=totals, parts=records(parts)),
        brand_gap=brand_gap(sql["03"]["user_type_within_category"]),
        sensitivity=records(sql["07"]["sensitivity"]), return_definition=records(sql["07"]["return_definition"]), validation=records(sql["07"]["validation"]),
        scenarios=scenarios(o), experiment=experiment(o),
    )
    c.REPORTS.mkdir(exist_ok=True)
    (c.REPORTS / "results.json").write_text(json.dumps(results, indent=1) + "\n", encoding="utf-8", newline="\n")
    tab = c.REPORTS / "tableau"
    tab.mkdir(exist_ok=True)
    tables = {"daily": sql["06"]["daily"], "segment_funnel": seg, "cohort_retention": sql["05"]["weekly_retention"],
              "month_segment": month, "abandoned_by_price": sql["04"]["abandoned_by_price"], "cart_coverage": sql["dq"]["cart_coverage_by_day"]}
    for name, t in tables.items():
        t.to_csv(tab / f"{name}.csv", index=False, float_format="%.6g", lineterminator="\n")
    return results


FILES = {"01": "01_metric_definitions.sql", "02": "02_funnel_strict.sql", "03": "03_segment_funnel.sql",
         "04": "04_time_to_purchase_and_abandoned_cart.sql", "05": "05_cohorts_and_retention.sql",
         "06": "06_october_november_mix_and_rates.sql", "07": "07_sensitivity_and_validation.sql", "dq": "00_data_quality.sql"}


def run_sql(skip_build=False):
    """Run every SQL file in dependency order. `skip_build` reuses the base tables from an earlier run."""
    con = db.open_db()
    db.attach_events(con)
    if not skip_build:
        db.run_file(con, "00_build_base.sql", verbose=True)
    out = {k: db.run_file(con, f, verbose=True, only=["strict_funnel"] if skip_build and k == "02" else None) for k, f in
           [("02", FILES["02"]), *[(k, f) for k, f in FILES.items() if k != "02"]]}
    con.close()
    return out
