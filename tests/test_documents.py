"""Numbers quoted in the documents must equal the computed results."""
import re

import pandas as pd
import pytest

from cartleaks.config import ROOT

DOCS = ["README.md", "reports/brief.md", "reports/data_quality.md", "docs/methodology.md"]


@pytest.fixture(scope="module")
def quoted(results):
    r = results
    seg = pd.DataFrame(r["segments"]).set_index("segment")
    o = pd.DataFrame(r["return_opportunity"]).set_index("user_group")
    al, t, e = o.loc["All"], r["decomposition"]["totals"], r["experiment"]
    ab = pd.DataFrame(r["abandoned_by_price"]).set_index("price_band")
    top = ab.loc["5. 500 and over"]
    p0 = lambda v: f"{v * 100:.0f}%"
    p1 = lambda v: f"{v * 100:.1f}%"
    p2 = lambda v: f"{v * 100:.2f}%"
    time = pd.DataFrame(r["time_to_purchase"]).set_index("band").share_of_purchases
    value = next(a["value"] for a in r["abandoned_value"] if a["outcome"] == "abandoned")
    core = [p0(al.return_rate), p0(al.recovery_rate_among_returners), p0(seg.rate["Bought before"]), p0(seg.rate["Visited before"]),
            f"{e['n_per_arm_5pct']:,}", f"{value / 1e6:.1f}M", f"{al.returned_users - al.recovered_users:,.0f}",
            p0(seg.rate["5. 500 and over"]), p0(seg.rate["1. Under 50"])]
    shares = [f"{p0(top.carts / ab.carts.sum())} of carts", f"{p0(top.abandoned_value / ab.abandoned_value.sum())} of abandoned value",
              p0(time["5 minutes"]), p0(time["1 hour"]), p2(t["before"]), p2(t["after"]), f"{round(e['eligible_per_week']):,}", p1(e["baseline"]),
              f"{r['brand_gap']['raw'] * 100:.1f} points", f"{r['brand_gap']['adjusted'] * 100:.1f}"]
    rows = [f"| {s['recovery']:.0%} | {s['extra_buyers_per_week']:,.0f} | {s['value_per_week'] / 1e6:.2f}M | {s['implied_relative_lift']:.1%} |" for s in r["scenarios"]]
    g = r["gaps"][0]
    conv = pd.DataFrame(r["conversion"]).set_index(["unit", "period"]).conversion
    clean = seg[seg.dimension == "user_type"]
    brief = [f"{clean.n_viewed.sum():,}", f"{clean.n_carted.sum():,}", f"{clean.n_bought.sum():,}", p1(clean.n_bought.sum() / clean.n_carted.sum()),
             f"{g['difference'] * 100:.1f} points (95% interval {g['lo'] * 100:.1f} to {g['hi'] * 100:.1f})",
             p1(conv["session", "clean"]) + " of sessions", p1(conv["user", "clean"]) + " of users",
             f"{abs(t['mix']) * 100:.2f} points", f"{abs(t['rate']) * 100:.2f} points", *[f"{s['n_per_arm']:,}" for s in e["sizes"]],
             p0(o.stalled_users["Never bought in the data"] / al.stalled_users), f"({p1(seg.view_to_cart['5. 500 and over'])} against {p1(seg.view_to_cart['1. Under 50'])}",
             p0(min(k["repeat_rate_30d"] for k in r["cohorts"] if k["repeat_rate_30d"])), p0(max(k["repeat_rate_30d"] for k in r["cohorts"] if k["repeat_rate_30d"]))]
    seen, price = pd.DataFrame(r["return_content"]), pd.DataFrame(r["price_and_type"])
    gap = lambda k: f"{(price[k].iloc[-1] - price[k].iloc[0]) * 100:.1f}"
    looked = [f"{seen.users[0] - seen.bought[0]:,}", f"{p0(r['return_comparison'][0]['return_rate'])} ", f"{p0(price.share_in_shared_types[0])} of carts under 50"]
    core += looked
    readme = [f"{p0(seen.share_of_returners[0])} looked at a product they had carted, {p0(seen.share_of_returners[1])} looked only", f"and {p0(seen.share_of_returners[2])} at neither",
               f"predicts {gap('expected')} of the {gap('cart_to_purchase')} points"]
    brief += [f"| {x.users:,} | {p0(x.share_of_returners)} | {x.bought:,} |" for x in seen.itertuples()]
    brief += [f"Of the {al.recovered_users:,.0f} buyers, {seen.bought_carted_product.sum():,} bought", f"would be {gap('expected')} points, against {gap('cart_to_purchase')} observed"]
    rd = r["return_definition"][0]
    daily = pd.read_csv(ROOT / "reports" / "tableau" / "daily.csv")
    nov = next(x for x in r["strict_funnel"] if x["month"] == "2019-11" and x["unit"].startswith("product"))
    octo = next(x for x in r["strict_funnel"] if x["month"] == "2019-10" and x["unit"].startswith("product"))
    five = pd.DataFrame(r["sensitivity"]).set_index("scenario")
    main, wide = five.loc["1. Main analysis"], five.loc["5. Keep the 14-17 Nov outage and sale"]
    outage_carts, outage_buys = wide.carted - main.carted, wide.carted * wide.cart_to_purchase - main.carted * main.cart_to_purchase
    trend = [f"{p0(octo['bought_after_cart'] / octo['carted'])} to {p0(nov['bought_after_cart'] / nov['carted'])}",
             f"November back at {p0((nov['bought_after_cart'] - outage_buys) / (nov['carted'] - outage_carts))}"]
    assert daily.cart_coverage[daily.day < "2019-11-08"].max() < 0.6
    q = r["quality"]
    v, tt, ph = q["volume_checks"][0], pd.DataFrame(q["totals_by_type"]), pd.DataFrame(q["purchase_history_checks"])
    cover = pd.read_csv(ROOT / "reports" / "tableau" / "cart_coverage.csv")
    outage = cover[cover.day == "2019-11-15"]
    assert outage.purchased_pairs.sum() == 0
    dq = [f"{v[k]:,.0f}" for k in ("event_rows", "users", "sessions", "repeated_rows", "bot_events", "sessions_over_24h")]
    dq += [f"{outage.carted_pairs.sum():,} carted products", f"{v['bot_users']:.0f} users", trend[1]]
    dq += [f"{tt[k].sum():,}" for k in ("zero_price", "price_2500_plus", "no_category_code", "no_brand", "no_session")]
    dq += [f"{ph[k].sum():,}" for k in ("without_prior_view", "without_prior_cart")]
    dq += [f"| {p1(s['cart_to_purchase'])} | {p1(s['under_100'])} | {p1(s['from_100'])} |" for s in r["sensitivity"][1:]]
    return {"README.md": core + shares + readme + rows + trend, "reports/brief.md": core + shares + rows + brief + trend, "reports/data_quality.md": dq,
            "docs/methodology.md": [p0(time["1 hour"]), f"{p1(rd['return_rate'])} return and {p1(rd['recovery_rate_among_returners'])} of them buy, "
                                   f"against {p1(al.return_rate)} and {p1(al.recovery_rate_among_returners)}"]}


@pytest.mark.parametrize("doc", DOCS)
def test_quoted_numbers_match_results(doc, quoted):
    text = " ".join((ROOT / doc).read_text(encoding="utf-8").split())
    assert not [q for q in quoted[doc] if q not in text]


@pytest.mark.parametrize("doc", DOCS)
def test_local_links_exist(doc):
    path = ROOT / doc
    links = [x for x in re.findall(r"\]\(([^)#]+)\)", path.read_text(encoding="utf-8")) if not x.startswith("http")]
    assert not [x for x in links if not (path.parent / x).exists()]
