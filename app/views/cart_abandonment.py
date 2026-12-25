import streamlit as st

from ui import charts, components as ui, data, filters
from ui.format import PRICES, count, label, pct, short

ui.page_title("Cart abandonment", "What happens to a product after it is added to a cart, and whether the shopper returns for it.")
on = filters.bar("main_category", "price_band")
everything = data.table("carts")
c = data.keep(everything, **on)
if c.carts.sum() < data.MIN_CARTS:
    ui.note("<b>Too few carts for a reliable rate.</b> Remove a filter to see results.", warn=True)
    st.stop()
n = c.groupby("outcome").carts.sum().reindex(["bought", "bought a substitute", "abandoned"], fill_value=0)
total = n.sum()
ui.heading("A week later", f"{count(total)} products carted on 18–23 November, the only clean days with a full week of follow-up")
words = [f"{pct(n['bought'] / total)} bought", pct(n["bought a substitute"] / total), f"{pct(n['abandoned'] / total)} abandoned"]
names = ["Bought by the same shopper", "Bought another product in the category instead", "Neither, so counted as abandoned"]
kinds = ["kept", "ctx", "lost"]
share = [v / total for v in n]
st.html('<div class="zf"><div class="zb">' + "".join(
    f'<span class="{k}{"" if s > .3 else " mid"}" style="flex:{s:.5f} 1 0" tabindex="0" data-tip="{m}&#10;{count(v)} ({pct(s, 1)})"><em>{w if s > .05 else ""}</em></span>' for k, v, s, m, w in zip(kinds, n, share, names, words)) + "</div></div>")
ui.legend(*zip(kinds, names))

ui.gap()
left, right = st.columns(2, gap="large")
with left:
    ui.heading("Carts are bought quickly", "Of the carts bought within a week, the share bought by each time")
    b = c[c.outcome == "bought"]
    ui.bars([(t, (k := b[b.five_minutes < step].carts.sum()) / n["bought"], pct(k / n["bought"]), "") for t, step in
             (("5 minutes", 1), ("10 minutes", 2), ("30 minutes", 6), ("1 hour", 12), ("1 day", 288), ("7 days", 10**6))], top=1)
    ui.text("This is why a cart left for an hour is treated as stalled.")
with right:
    k = data.keep(everything, main_category=on["main_category"])
    ab = k[k.outcome == "abandoned"].groupby("price_band")[["carts", "value"]].sum()
    al = k.groupby("price_band").carts.sum()
    ui.heading("Where the abandoned value sits", "Every price band in the chosen category. The price filter does not apply to this table.")
    ui.table(["Price", "Share of carts", "Abandoned", "Share of abandoned value"],
             [[label(p), pct(al[p] / al.sum()), pct(ab.carts.get(p, 0) / al[p]), pct(ab.value.get(p, 0) / ab.value.sum())] for p in PRICES if al.get(p, 0) >= data.MIN_CARTS], bold=(3,))
    ui.text(f"Abandoned value here: {short(ab.value.sum())}, in the data’s unstated currency. It is a ceiling, not lost revenue.")

ui.gap()
ui.heading("Do they come back?", "Shoppers whose cart was still unbought after an hour. The price filter uses their most expensive stalled product. The category filter does not apply here.")
HOURS = {2: "2 hours", 6: "6 hours", 12: "12 hours", 24: "1 day", 48: "2 days", 72: "3 days", 96: "4 days", 120: "5 days", 168: "7 days"}
if "pick_window" not in st.session_state:
    st.session_state["pick_window"] = 168
with st.container(horizontal=True, vertical_alignment="top", gap="large"):
    who = filters.switch("Shoppers", {"All": "All", "past": "Bought before", "never": "Never bought"}, "pick_who")
    hours = st.select_slider("Returned within", list(HOURS), key="pick_window", format_func=HOURS.get, width=420)
r = data.keep(data.table("returns"), price_band=on["price_band"], bought_before={"All": None, "past": True, "never": False}[who])
stalled = r.shoppers.sum()
by_hour = r.dropna(subset="hours_to_return").groupby("hours_to_return")[["shoppers", "bought_after"]].sum()
by_hour.index = by_hour.index.astype(int)
by_hour = by_hour.reindex(range(169), fill_value=0)
by_hour.loc[167] += by_hour.loc[168]  # a return at exactly 7 days
by_hour = by_hour.loc[:167]
inside = by_hour.loc[:hours - 1].sum()
left, right = st.columns([1.7, 1], gap="large")
with left:
    curve = by_hour.shoppers.cumsum() / stalled
    marks = sorted({*range(2, 25), *range(24, 169, 6)})
    charts.return_curve(marks, [curve[h - 1] for h in marks], hours)
with right:
    ui.figure(pct(inside.shoppers / stalled, 1), f"returned: {count(inside.shoppers)} of {count(stalled)} shoppers")
    ui.figure(pct(inside.bought_after / inside.shoppers, 1) if inside.shoppers else "–", f"of them bought within 7 days of the cart: {count(inside.bought_after)}")
    ui.text(f"<b>{count(inside.shoppers - inside.bought_after)}</b> returned and did not buy")

ui.gap()
left, right = st.columns(2, gap="large")
published = data.results()
with left:
    ui.heading("What did they look at?", "Every shopper who returned, by what they viewed in the rest of the week. No filter applies here.")
    seen = published["return_content"]
    names = {"1. Carted product": "Carted product", "2. Same category only": "Category only", "3. Neither": "Neither"}
    ui.bars([(names[x["looked_at"]], x["share_of_returners"], pct(x["share_of_returners"]), f"of {count(sum(y['users'] for y in seen))}") for x in seen], top=1)
    exact, bought = (sum(x[k] for x in seen) for k in ("bought_carted_product", "bought"))
    ui.text(f"A return is a view of any product, so it does not always mean interest in the cart. Of the {count(bought)} who bought, {count(exact)} bought a product they had carted. The rest bought another in its category.")
with right:
    ui.heading("Is that a high return rate?", "Shoppers who viewed a product 1 hour to 7 days later. No cart: viewed products but carted and bought nothing.")
    o, plain = published["return_opportunity"][0], published["return_comparison"][0]
    ui.bars([("Left a cart", o["return_rate"], pct(o["return_rate"]), f"of {count(o['stalled_users'])}"), ("No cart", plain["return_rate"], pct(plain["return_rate"]), f"of {count(plain['users'])}")], top=1)
    ui.note("<b>Many shoppers return without a cart too.</b> People who add to a cart already show more intent, so the gap does not mean the cart brought them back.")

ui.gap()
left, right = st.columns(2, gap="large")
with left:
    ui.heading("Later returners buy less often, partly by definition", "Share who bought, by time of first return")
    day = by_hour.groupby(by_hour.index // 24).sum()
    ui.bars([("Within a day" if i == 0 else f"Day {i + 1}", x.bought_after / x.shoppers, pct(x.bought_after / x.shoppers), f"of {count(x.shoppers)}") for i, x in day.iterrows() if x.shoppers >= data.MIN_CARTS], top=.4)
with right:
    strict = published["return_definition"][0]
    ui.note("<b>Read this chart with care.</b> Purchases count up to 7 days after the cart, so a shopper who returns on day 7 has under a day left to buy. The chart does not show that a faster reminder would work better.")
    ui.note(f"<b>A stricter definition changes little.</b> Requiring a 30-minute break before the return gives {pct(strict['return_rate'], 1)} returning and {pct(strict['recovery_rate_among_returners'], 1)} of them buying, "
            f"against {pct(o['return_rate'], 1)} and {pct(o['recovery_rate_among_returners'], 1)} in the main analysis.")
    ui.note("<b>The reasons are unknown.</b> Delivery cost, stock, payment errors and removed items are not in the data.")
