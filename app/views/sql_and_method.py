import re
from html import escape

import streamlit as st

from ui import components as ui, data, filters
from ui.format import count, pct

r = data.results()
q = r["quality"]
v, kinds = q["volume_checks"][0], q["totals_by_type"]
add = lambda k: sum(x[k] for x in kinds)
ui.page_title("SQL and method", "How 110 million events became the numbers in this app, and where they should not be trusted.")
ui.gap()
ui.heading("From raw events to answers")
st.html(f'<div class="pipe"><div><b>Collect</b>Two public files from REES46: {count(v["event_rows"])} events, 4.6 GB</div><div><b>Convert</b>Typed files, one folder per day. No row dropped</div>'
        '<div><b>Check</b>Quality rules, then choose the days that can be trusted</div><div><b>Query</b>SQL in DuckDB: one row per product in a visit</div>'
        '<div><b>Summarise</b>Small tables with no shopper or visit IDs, used by this app</div></div>')

ui.gap()
ui.heading("The SQL, by question")
QUERIES = {
    "Can carts be trusted?": ("00_data_quality.sql", "cart_coverage_by_day", "Of the products bought each day, how many had a cart logged earlier in the same visit?"),
    "Where do products leak?": ("02_funnel_strict.sql", "strict_funnel", "How many viewed products reach the cart and are then bought, in order?"),
    "Who completes carts?": ("03_segment_funnel.sql", "segment_funnel", "The same funnel for each category, price band, brand tier and customer type."),
    "Do shoppers return?": ("04_time_to_purchase_and_abandoned_cart.sql", "return_opportunity", "Of the shoppers with a stalled cart, how many return within 7 days, and how many of those buy?"),
    "What do they view?": ("04_time_to_purchase_and_abandoned_cart.sql", "return_content", "When shoppers return, do they look at a product they had carted, only its category, or neither?"),
    "Is it price?": ("03_segment_funnel.sql", "price_and_type", "How much of the price pattern would product type alone predict?"),
    "Do the findings hold?": ("07_sensitivity_and_validation.sql", "sensitivity", "The headline rate again, under other reasonable choices."),
}
pick = filters.switch("Question", {k: k for k in QUERIES}, "pick_sql", hidden=True)
file, name, about = QUERIES[pick]
WORDS = r"\b(SELECT|FROM|WHERE|GROUP BY|ORDER BY|WITH|AS|COUNT|SUM|AVG|MIN|MAX|MEDIAN|FILTER|FULL JOIN|LEFT JOIN|JOIN|USING|ON|AND|OR|NOT|NULL|IS|CASE|WHEN|THEN|ELSE|END|COALESCE|DISTINCT|GROUPING SETS|GROUPING|BETWEEN|IN|INTERVAL|ALL|UNION ALL|DATE)\b"
paint = re.sub(rf"(--[^\n]*)|{WORDS}", lambda m: f"<i>{m[1]}</i>" if m[1] else f"<b>{m[2]}</b>", escape(data.sql(file, name), quote=False))
ui.text(about)
st.html(f'<pre class="sql" tabindex="0">{paint}</pre>')
ui.text(f"From sql/{file}. This is the text the pipeline runs.")

ui.gap()
left, right = st.columns(2, gap="large")
with left:
    ui.heading("Which records were used")
    ui.table(["Check", "Records", "Decision"], [
        ["Exact repeats", count(v["repeated_rows"]), "Repeated carts and purchases removed"], ["Price of zero", count(add("zero_price")), "Excluded"], ["No session ID", count(add("no_session")), "Excluded"],
        ["Over 500 views in a day", f"{count(v['bot_users'])} users", "Excluded as automated"], ["Visits over 24 hours", count(v["sessions_over_24h"]), "Kept, then tested"],
        ["No category recorded", count(add("no_category_code")), "Kept and labelled"], ["No brand recorded", count(add("no_brand")), "Kept and labelled"]], left=(2,), wrap=(2,))
with right:
    ui.heading("Do the choices change the answer?")
    ui.table(["Choice", "Overall", "Under 100", "100 and over"], [[s["scenario"][3:].replace("14-17", "14–17"), pct(s["cart_to_purchase"], 1), pct(s["under_100"], 1), pct(s["from_100"], 1)] for s in r["sensitivity"]], bold=(1,), wrap=(0,))
    ui.text("Share of carted products bought in the same visit. Cheaper products leak more in every row. The level moves only when unreliable days are included.")

ui.gap()
ui.heading("Definitions and limits")
for title, body in [
    ("Customer types", "Set on the day of each event. Bought before: purchased on an earlier day in the data. Visited, never bought: seen on an earlier day without a purchase. New: not seen since 1 October, so at least 38 days."),
    ("Abandoned, stalled and returned", "Abandoned: not bought within 7 days, and nothing else in the category bought instead. Stalled: still unbought after an hour. Returned: a view of any product, not only the carted one, from 1 hour to 7 days after the first stalled cart."),
    ("Intervals", "95% intervals allow for one shopper carting many products. Single segments use a bootstrap that resamples users 2,000 times. Combined filters use a formula that agrees with it closely. Intervals are narrow because the data is large. They do not cover season, missing logging or other bias."),
    ("What the data does not contain", "Order IDs, devices, traffic sources, locations, currency, removed cart items, stock, delivery cost and checkout steps. Shopping before 1 October is unseen."),
    ("Reproduce it", "The repository has the full pipeline, tests and pinned versions. A full run downloads 4.6 GB and needs about 20 GB of free disk. This app reads only small summary tables.")]:
    with st.expander(title):
        ui.text(body)
