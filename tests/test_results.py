"""Checks on the saved results of the full run: totals agree, and derived numbers follow from their inputs."""
import json

import pandas as pd
import pytest

from cartleaks import config as c, stats


def table(results, key):
    return pd.DataFrame(results[key])


def test_every_validation_rule_reports_zero_problems(results):
    v = table(results, "validation")
    assert len(v) == 7 and (v.problems == 0).all()


def test_all_raw_rows_are_accounted_for(results):
    log = json.loads((c.REPORTS / "load_log.json").read_text())
    rows = sum(m["rows"] for m in log.values())
    q = results["quality"]
    assert rows == 109_950_743
    assert q["volume_checks"][0]["event_rows"] == rows
    assert sum(r["event_rows"] for r in q["totals_by_type"]) == rows
    assert {m["days"] for m in log.values()} == {31, 30}


def test_each_segment_dimension_splits_the_same_carts(results):
    s = table(results, "segments")
    total = results["sensitivity"][0]["carted"]
    for dim in ("price_band", "brand_tier", "user_type"):
        assert s[s.dimension == dim].n_carted.sum() == total


def test_bootstrap_rate_equals_sql_rate_and_sits_inside_its_interval(results):
    s = table(results, "segments")
    assert s.rate.to_numpy() == pytest.approx(s.cart_to_purchase.to_numpy())
    assert (s.lo < s.rate).all() and (s.rate < s.hi).all()


def test_decomposition_adds_up_and_matches_parts(results):
    d = results["decomposition"]
    t, p = d["totals"], pd.DataFrame(d["parts"])
    assert t["mix"] + t["rate"] == pytest.approx(t["change"])
    assert (p.share_before * p.rate_before).sum() == pytest.approx(t["before"])
    assert (p.share_after * p.rate_after).sum() == pytest.approx(t["after"])


def test_cart_outcomes_cover_every_cart(results):
    a = table(results, "abandoned_value").set_index("outcome")
    assert a.share_of_carts.sum() == pytest.approx(1)
    assert a.loc["abandoned", "value"] == pytest.approx(table(results, "abandoned_by_price").abandoned_value.sum())
    last = results["time_to_purchase"][-1]
    assert last["bought_by_then"] == a.loc["bought", "carts"]


def test_scenarios_and_power_follow_from_the_measured_baseline(results):
    o = table(results, "return_opportunity").set_index("user_group").loc["All"]
    e = results["experiment"]
    assert e["baseline"] == pytest.approx(o.recovered_users / o.returned_users)
    assert e["n_per_arm_5pct"] == stats.n_per_arm(e["baseline"], 0.05)
    five = next(s for s in results["scenarios"] if s["recovery"] == 0.05)
    assert five["value_per_week"] == pytest.approx((o.returned_users - o.recovered_users) * 0.05 * 7 / 6 * o.average_recovered_price)


def test_incomplete_cohorts_have_no_rate(results):
    k = table(results, "cohorts")
    assert k[~k.has_full_30_days.astype(bool)].repeat_rate_30d.isna().all()
    assert k.has_full_30_days.sum() == 4


def test_tableau_extracts_hold_no_user_level_columns():
    for f in (c.REPORTS / "tableau").glob("*.csv"):
        cols = set(pd.read_csv(f, nrows=2).columns)
        assert not cols & {"user_id", "user_session"}, f.name
