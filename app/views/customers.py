import streamlit as st

from ui import components as ui, data, filters
from ui.format import USERS, count, label, pct, short

ui.page_title("Customer behaviour", "Shopping history separates carts that get bought from carts that do not. It describes who buys. It does not prove why.")
on = filters.bar("main_category", "price_band")
groups = [(u, data.select(user_type=u, **on)) for u in USERS]
about = {"Bought before": "Purchased on an earlier day", "New": "Not seen since 1 October", "Visited before": "Seen on an earlier day, no purchase"}
left, right = st.columns([1.55, 1], gap="large")
with left:
    ui.heading("Cart completion by customer type", "Share of carted products bought in the same visit, 19 clean days")
    shown = [(label(u), about[u], s) for u, s in groups if s.enough]
    if shown:
        ui.intervals(shown)
    if len(shown) < 3:
        ui.text(f"Not shown, under 100 carts: {', '.join(label(u) for u, s in groups if not s.enough)}.")
    ui.note("“New” is not the same as “never bought”. A shopper seen before without buying is counted separately, and overall that group completes the fewest carts.")
with right:
    ui.heading("What happens to 1,000 viewed products", "By customer type")
    per = lambda n, s: f"{1000 * n / s.viewed:.0f}"
    ui.table(["Customer type", "Carted", "Bought", "Left in cart"], [[label(u), per(s.carted, s), per(s.bought, s), per(s.carted - s.bought, s)] for u, s in groups if s.enough], bold=(2,))
    ui.text("Each carted product is either bought in the same visit or left in the cart. Rounding can move a figure by 1.")

ui.gap()
ui.heading("Does the gap hold everywhere?", "Cart completion for each customer type, all other filters off. Groups under 500 carted products are left blank.")
by = filters.switch("Split by", {"main_category": "Category", "price_band": "Price", "brand_tier": "Brand"}, "pick_split", hidden=True)


def cell(value, user):
    s = data.select(**{by: value, "user_type": user})
    if s.carted < 500:
        return None
    return s.rate, f"{label(value)}, {label(user).lower()}\n{pct(s.rate, 1)} ({pct(s.lo, 1)} to {pct(s.hi, 1)})\n{count(s.carted)} carted products"


ui.heat(filters.NAMES[by], [label(u) for u in USERS], [(label(v), [cell(v, u) for u in USERS]) for v in filters.values(by)])

ui.gap()
left, right = st.columns(2, gap="large")
with left:
    d = data.table("buying_days")
    total = d.buyers.sum()
    ui.heading("Most buyers buy on one day", f"Days with a purchase, October and November. {count(total)} buyers.")
    ui.bars([("6 or more days" if n == 6 else f"{n} day{'s' if n > 1 else ''}", b, pct(b / total), short(b)) for n, b in zip(d.days, d.buyers)])
with right:
    ui.heading("Repeat purchase within 30 days", "By week of first purchase in the data. Only weeks with full follow-up.")
    weeks = {"2019-09-30": "1–6 October", "2019-10-07": "7–13 October", "2019-10-14": "14–20 October", "2019-10-21": "21–27 October"}
    ui.bars([(weeks[c["cohort_week"]], c["repeat_rate_30d"], pct(c["repeat_rate_30d"]), f"of {short(c['first_time_buyers'])}") for c in data.results()["cohorts"] if c["has_full_30_days"]], top=.5)
    ui.note("<b>Do not read the fall as lost loyalty.</b> The data starts on 1 October, so the first weeks collect the most frequent customers.")
