"""The app must show the published results, work with every filter, and expose nothing private."""
import json
import re
import shutil

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from cartleaks import app_data, config as c, stats
from ui import data, filters

ENTRY = str(c.ROOT / "app" / "streamlit_app.py")
PAGES = {"overview": "Most shoppers return", "funnel": "Conversion funnel", "customers": "Customer behaviour", "cart_abandonment": "Cart abandonment", "product_and_price": "Product and price", "experiment_lab": "Experiment lab", "sql_and_method": "SQL and method"}


def open_page(name, **state):
    at = AppTest.from_file(ENTRY, default_timeout=60)
    for k, v in state.items():
        at.session_state[k] = v
    at.run()
    return at if name == "overview" else at.switch_page(f"views/{name}.py").run()


def body(at):
    assert not at.exception, at.exception
    text = " ".join(e.proto.body for e in at.get("html"))
    text = re.sub(r"<style>.*?</style>", "", text, flags=re.S)
    assert not re.search(r"\bnan\b|\bNone\b|\binf\b", re.sub(r"<[^>]+>", " ", text)), "missing value on the page"
    return text


def test_tables_agree_with_published_results(results):
    app_data.check({n: data.table(n) for n in data.TABLES}, results)


def test_formula_interval_agrees_with_bootstrap(results):
    f = data.table("filters").set_index(data.DIMS)
    for s in results["segments"]:
        r = f.loc[tuple(s["segment"] if d == s["dimension"] else "All" for d in data.DIMS)]
        rate, lo, hi = stats.clustered_ratio(r.bought, r.carted, r.bb, r.bc, r.cc)
        assert rate == pytest.approx(s["rate"], abs=1e-9)
        assert max(abs(lo - s["lo"]), abs(hi - s["hi"])) < 0.004, s["segment"]


def test_clustered_ratio_equals_known_formula_when_users_are_independent():
    rate, lo, hi = stats.clustered_ratio(30, 100, 30, 30, 100)
    assert rate == 0.3 and hi - rate == pytest.approx(1.959964 * (0.3 * 0.7 / 100) ** 0.5) and rate - lo == pytest.approx(hi - rate)


def test_filters_add_up():
    f = data.table("filters")
    for dim in data.DIMS:
        others = [d for d in data.DIMS if d != dim]
        parts = f[f[dim] != "All"].groupby(others)[["viewed", "carted", "bought"]].sum()
        whole = f[f[dim] == "All"].set_index(others)[["viewed", "carted", "bought"]]
        assert (parts.sort_index() == whole.sort_index()).all().all(), dim
    assert ((f.bought <= f.carted) & (f.carted <= f.viewed) & (f.buyers <= f.shoppers) & (f.shoppers <= f.carted) & (f.shoppers <= f.viewers)).all()


def test_scenarios_match_published(results):
    o = results["return_opportunity"][0]
    for s in results["scenarios"]:
        got = stats.scenario(o["returned_users"] - o["recovered_users"], o["recovered_users"], s["recovery"], o["average_recovered_price"], c.CART_DAYS)
        assert all(got[k] == pytest.approx(s[k]) for k in got)


@pytest.mark.parametrize("theme", ["Dark", "Light"])
def test_text_contrast(theme):
    from ui.theme import TOKENS

    def light(h):
        rgb = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        return sum(w * (v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4) for w, v in zip((0.2126, 0.7152, 0.0722), rgb))

    t = TOKENS[theme]
    for text, ground in [("ink", "bg"), ("ink2", "bg"), ("ink2", "panel"), ("on", "kept"), ("on", "lost"), ("onctx", "ctx"), ("kept", "panel")]:
        a, b = sorted((light(t[text]), light(t[ground])), reverse=True)
        assert (a + 0.05) / (b + 0.05) >= 4.5, (text, ground)


def test_no_personal_or_raw_data_in_app_tables():
    files = list(c.APP_DATA.glob("*.parquet"))
    assert sorted(p.stem for p in files) == sorted(data.TABLES)
    assert sum(p.stat().st_size for p in files) < 1_000_000
    for p in files:
        assert not {"user_id", "user_session", "event_time"} & set(pd.read_parquet(p).columns)


@pytest.mark.parametrize("name", PAGES)
@pytest.mark.parametrize("theme", ["Dark", "Light"])
def test_every_page_opens(name, theme):
    assert PAGES[name] in body(open_page(name, theme=theme))


def test_headline_numbers_are_the_published_ones(results):
    o, text = results["return_opportunity"][0], body(open_page("overview"))
    for want in (f"{o['stalled_users']:,}", f"{o['returned_users']:,}", f"{o['returned_users'] - o['recovered_users']:,}", "59%", "18%", "29,665", "17.7%", "62%", "42%", "30%", "Designed, not run"):
        assert want in text, want


@pytest.mark.parametrize("unit", ["products", "shoppers"])
@pytest.mark.parametrize("by", data.DIMS)
def test_funnel_comparisons(unit, by):
    text = body(open_page("funnel", pick_unit=unit, pick_by=by))
    assert ("967,132" if unit == "products" else "485,928") in text
    for v in filters.values(by):
        assert f"{data.select(unit, **{by: v}).carted:,}" in text


def test_filters_change_numbers_and_carry_between_pages():
    at = open_page("funnel")
    at.selectbox(key="pick_price_band").set_value("1. Under 50").run()
    assert "230,482" in body(at)
    at.switch_page("views/cart_abandonment.py").run()
    assert at.selectbox(key="pick_price_band").value == "1. Under 50" and "63,870" in body(at)
    at.button(key="clear").click().run()
    assert at.selectbox(key="pick_price_band").value == "All" and "255,877" in body(at)


def test_untouched_filters_keep_their_label():
    """A filter nobody touched must still read 'All categories' after another one changes."""
    at = open_page("funnel")
    for _ in range(2):
        at.selectbox(key="pick_price_band").set_value("2. 50-100").run()
        for d in data.DIMS:
            assert at.selectbox(key=f"pick_{d}").value == ("2. 50-100" if d == "price_band" else "All")


def test_every_pair_of_filters_gives_a_page_or_a_clear_message():
    at = open_page("funnel")
    for cat in filters.values("main_category"):
        at.session_state["pick_main_category"] = cat
        at.session_state["pick_price_band"] = "5. 500 and over"
        at.session_state["pick_user_type"] = "New"
        at.run()
        s = data.select(main_category=cat, price_band="5. 500 and over", user_type="New")
        assert (f"{s.carted:,}" if s.enough else "Too few carts") in body(at)


@pytest.mark.parametrize("name", ["customers", "cart_abandonment", "product_and_price"])
def test_category_filter_on_other_pages(name):
    at = open_page(name)
    for cat in filters.values("main_category"):
        at.session_state["pick_main_category"] = cat
        body(at.run())


def test_return_window(results):
    o = results["return_opportunity"][0]
    assert f"{o['returned_users']:,} of {o['stalled_users']:,}" in body(open_page("cart_abandonment"))
    r = data.table("returns")
    day = r[r.hours_to_return < 24]
    text = body(open_page("cart_abandonment", pick_window=24))
    assert f"{day.shoppers.sum():,} of {o['stalled_users']:,}" in text and f"{day.bought_after.sum():,}" in text


@pytest.mark.parametrize("group, who", [("Bought before", "past"), ("Never bought in the data", "never")])
def test_return_groups_match_published(results, group, who):
    o = next(x for x in results["return_opportunity"] if x["user_group"] == group)
    text = body(open_page("cart_abandonment", pick_who=who))
    assert f"{o['returned_users']:,} of {o['stalled_users']:,}" in text and f"{o['recovery_rate_among_returners'] * 100:.1f}%" in text


def test_lab_calculators_match_published(results):
    for s in results["experiment"]["sizes"]:
        assert f"{s['n_per_arm']:,}" in body(open_page("experiment_lab", pick_lift=round(s["relative_lift"] * 100)))
    first = results["scenarios"][0]
    text = body(open_page("experiment_lab"))
    assert f"{first['extra_buyers_per_week']:,.0f}" in text and "No results exist" in text


def lab_row(text, name):
    """The value beside a label in the lab's scenario table, as shown on the page."""
    return re.search(rf"<td[^>]*>{name}</td><td[^>]*><b>([^<]+)</b>", text)[1]


def test_lab_scenarios_equal_published_values(results):
    """Regression: the lab once started from the average price rounded to 223 and showed 125,861 a week, not the published 125,978."""
    rows = ("Extra value a week, currency not stated", "Extra buyers a week", "Relative lift this would require")
    at = open_page("experiment_lab")
    assert lab_row(body(at), rows[0]) == "125,978" and lab_row(body(at), "Value of each recovered purchase") == "223.21"
    for s in results["scenarios"]:
        at.slider(key="pick_won").set_value(round(s["recovery"] * 100)).run()
        want = (f"{s['value_per_week']:,.0f}", f"{s['extra_buyers_per_week']:,.0f}", f"{s['implied_relative_lift']:.1%}")
        assert tuple(lab_row(body(at), r) for r in rows) == want
    at.slider(key="pick_won").set_value(1).run()
    at.slider(key="pick_value_change").set_value(50).run()
    assert lab_row(body(at), rows[0]) == f"{results['scenarios'][0]['value_per_week'] * 1.5:,.0f}"
    at.slider(key="pick_value_change").set_value(0).run()  # moving the slider back must restore the published figure
    assert lab_row(body(at), rows[0]) == "125,978"


def published(r):
    """What each page must show with no filter, worked out here from results.json and not with the app's own code."""
    n, p, p1 = (lambda v: f"{v:,.0f}"), (lambda v: f"{100 * v:.0f}%"), (lambda v: f"{100 * v:.1f}%")
    o, e, strict = r["return_opportunity"][0], r["experiment"], r["return_definition"][0]
    seg = {(s["dimension"], s["segment"]): s for s in r["segments"]}
    users, prices = ([s for s in r["segments"] if s["dimension"] == d] for d in ("user_type", "price_band"))
    viewed, carted, bought = (sum(s[k] for s in users) for k in ("n_viewed", "n_carted", "n_bought"))
    clean = {x["unit"]: x for x in r["conversion"] if x["period"] == "clean"}
    speed = {t["band"]: t["share_of_purchases"] for t in r["time_to_purchase"]}
    out = {a["outcome"]: a for a in r["abandoned_value"]}
    v = r["quality"]["volume_checks"][0]
    events = lambda k: sum(t[k] for t in r["quality"]["totals_by_type"])
    interval = lambda s: [p(s["rate"]), f"{p1(s['lo'])} to {p1(s['hi'])}", f"{n(s['n_carted'])} carted"]
    missed = o["returned_users"] - o["recovered_users"]
    returns = [n(o["stalled_users"]), n(o["returned_users"]), n(missed)]
    seen, plain = r["return_content"], r["return_comparison"][0]
    nov = next(x for x in r["strict_funnel"] if x["month"] == "2019-11" and x["unit"].startswith("product"))
    value = sum(a["abandoned_value"] for a in r["abandoned_by_price"])
    return {
        "overview": [*returns, f"{p(seen[0]['share_of_returners'])} of those who came back looked at a product they had carted", p(o["return_rate"]), p(o["recovery_rate_among_returners"]), p1(e["baseline"]), p1(e["baseline"] * 1.05), n(e["n_per_arm_5pct"]), n(carted), p(bought / carted),
                     *(p(s["rate"]) for s in users), p(prices[0]["rate"]), p(prices[-1]["rate"]), p(speed["5 minutes"]), p(speed["1 hour"]), p1(clean["session"]["conversion"]), p1(clean["user"]["conversion"]),
                     f"{v['event_rows'] / 1e6:.1f} million", f"{v['users'] / 1e6:.1f} million"],
        "funnel": [n(viewed), n(carted), n(carted - bought), n(clean["user"]["carters"]), p1(carted / viewed), p1(bought / carted), p1(bought / viewed), *(x for s in users for x in interval(s)),
                   n(r["sensitivity"][5]["carted"]), p1(r["sensitivity"][5]["cart_to_purchase"]), n(nov["carted"]), p1(nov["bought_after_cart"] / nov["carted"])],
        "customers": [*(x for s in users for x in interval(s)[:2]), *(p(k["repeat_rate_30d"]) for k in r["cohorts"] if k["has_full_30_days"]), n(sum(k["first_time_buyers"] for k in r["cohorts"]))],
        "cart_abandonment": [n(sum(a["carts"] for a in out.values())), *(n(a["carts"]) for a in out.values()), *(p1(a["share_of_carts"]) for a in out.values()), *(p(speed[k]) for k in ("5 minutes", "30 minutes", "1 hour", "24 hours")),
                             *(p(a["abandoned_rate"]) for a in r["abandoned_by_price"]), *(p(a["abandoned_value"] / value) for a in r["abandoned_by_price"]), f"{value / 1e6:.1f}M", *returns, n(o["recovered_users"]),
                             p1(o["return_rate"]), p1(o["recovery_rate_among_returners"]), p1(strict["return_rate"]), p1(strict["recovery_rate_among_returners"]),
                             *(p(x["share_of_returners"]) for x in seen), n(sum(x["bought_carted_product"] for x in seen)), p(plain["return_rate"]), n(plain["users"])],
        "product_and_price": [*(p1(k[x]) for k in r["price_and_type"] for x in ("cart_to_purchase", "expected")), *(x for s in prices for x in interval(s)), *(p1(s["view_to_cart"]) for s in prices),
                              *(f"{p1(q['cart_to_purchase'])} of {n(q['carted'])} carted products" for q in r["price_within_category"] if q["main_category"] in ("electronics", "apparel", "(none)"))],
        "experiment_lab": [p1(e["baseline"]), n(e["n_per_arm_5pct"]), n(2 * e["n_per_arm_5pct"]), n(e["eligible_per_week"]), f"{e['sizes'][1]['weeks_of_traffic']:.1f} weeks", n(missed), "223.21", "125,978", "564", "4.6%"],
        "sql_and_method": [n(v["event_rows"]), n(v["repeated_rows"]), n(events("zero_price")), n(events("no_session")), f"{v['bot_users']} users", n(v["sessions_over_24h"]), n(events("no_category_code")), n(events("no_brand")),
                           *(p1(s[k]) for s in r["sensitivity"] for k in ("cart_to_purchase", "under_100", "from_100"))],
    }


@pytest.mark.parametrize("name", PAGES)
def test_every_page_shows_the_published_figures(name, results):
    text = body(open_page(name))
    missing = [x for x in published(results)[name] if x not in text]
    assert not missing, missing


def test_documents_state_the_same_scenario(results):
    o, first = results["return_opportunity"][0], results["scenarios"][0]
    read = lambda f: (c.ROOT / f).read_text(encoding="utf-8")
    assert f"({o['average_recovered_price']:.2f})" in read("README.md") and f"{o['average_recovered_price']:.2f}" in read("docs/methodology.md")
    assert f"{first['value_per_week']:,.0f}" in read("docs/methodology.md")
    for s in results["scenarios"]:
        row = f"| {s['recovery']:.0%} | {s['extra_buyers_per_week']:,.0f} | {s['value_per_week'] / 1e6:.2f}M | {s['implied_relative_lift']:.1%} |"
        assert row in read("README.md") and row in read("reports/brief.md")


def test_one_percent_scenario_is_described_as_below_the_detectable_lift(results):
    e, lift = results["experiment"], results["scenarios"][0]["implied_relative_lift"]
    assert f"{lift:.1%}" == "4.6%" and lift < 0.05 and stats.n_per_arm(e["baseline"], 0.05) == e["n_per_arm_5pct"]
    needed = f"{stats.n_per_arm(e['baseline'], lift):,}"
    for name in ("README.md", "reports/brief.md"):
        text = " ".join((c.ROOT / name).read_text(encoding="utf-8").split())
        assert f"{lift:.1%} lift" in text and "slightly below the 5%" in text and needed in text and "matches the smallest" not in text
    assert "This is smaller than the 5% lift the test above is sized to detect." in body(open_page("experiment_lab"))


@pytest.mark.parametrize("order", ["carted", "left", "rate"])
def test_product_table_orders(order):
    p = data.table("products")
    p = p.assign(left=p.carted - p.bought, rate=p.bought / p.carted).sort_values(order, ascending=order == "rate").head(10)
    text = body(open_page("product_and_price", pick_order=order))
    assert all(str(i) in text for i in p.product_id)


def test_missing_results_are_explained(tmp_path, monkeypatch):
    monkeypatch.setattr(c, "APP_DATA", tmp_path)
    data.table.clear()
    try:
        at = AppTest.from_file(ENTRY, default_timeout=60).run()
        assert not at.exception and "missing or incomplete" in at.error[0].value
    finally:
        data.table.clear()


def test_updated_results_replace_the_cached_ones(tmp_path, monkeypatch):
    """A push updates the files under a running server. The next page load must read them."""
    shutil.copytree(c.REPORTS / "tableau", tmp_path / "tableau")
    old = json.loads((c.REPORTS / "results.json").read_text(encoding="utf-8"))
    monkeypatch.setattr(c, "REPORTS", tmp_path)
    for users in (99343, 77777):
        old["return_opportunity"][0]["stalled_users"] = users
        (tmp_path / "results.json").write_text(json.dumps(old) + " " * (users % 7), encoding="utf-8")
        assert f"{users:,} shoppers left a cart" in body(open_page("overview"))


def test_app_uses_only_results_files():
    code = "\n".join(p.read_text(encoding="utf-8") for p in (c.ROOT / "app").rglob("*.py"))
    assert not re.search(r"duckdb|DATA_DIR|[A-Z]:\\\\|/Users/", code)
    assert json.loads((c.REPORTS / "results.json").read_text(encoding="utf-8"))["seed"]
