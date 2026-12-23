import streamlit as st

from cartleaks import config as c, stats
from ui import charts, components as ui, data, filters
from ui.format import count, money, pct

r = data.results()
o, e = r["return_opportunity"][0], r["experiment"]
base, weekly = e["baseline"], e["eligible_per_week"]
ui.page_title("Experiment lab", "A test of a saved-cart reminder, shown when a shopper comes back to an unbought cart.")
st.html('<span class="tag">Designed, not run. No results exist.</span>')
for col, (name, sees) in zip(st.columns(2, gap="large"), [
        ("Control", "A returning shopper sees the page as it is today."),
        ("Treatment", "The same page, plus their saved products, current prices and one checkout button. It can be dismissed and appears once.")]):
    with col:
        st.html(f'<div class="fd"><b>{name}</b><p>{sees}</p></div>')

ui.gap()
for key, value in {"pick_lift": 5, "pick_power": .8, "pick_alpha": .05, "pick_won": 1, "pick_value_change": 0}.items():
    st.session_state.setdefault(key, value)
left, right = st.columns(2, gap="large")
with left:
    ui.heading("How many shoppers does it need?", f"Starting from {pct(base, 1)}, the share of returning shoppers who buy today")
    lift = st.slider("Smallest relative lift worth detecting", 2, 15, key="pick_lift", format="%d%%")
    with st.container(horizontal=True, gap="large"):
        power = filters.switch("Chance of detecting it", {.8: "80%", .9: "90%", .95: "95%"}, "pick_power")
        alpha = filters.switch("Chance of a false alarm", {.01: "1%", .05: "5%", .1: "10%"}, "pick_alpha")
    n = stats.n_per_arm(base, lift / 100, alpha, power)
    ui.figure(count(n), f"shoppers per group, {count(2 * n)} in total, to detect a move from {pct(base, 1)} to {pct(base * (1 + lift / 100), 1)}")
    ui.text(f"At the measured {count(weekly)} eligible shoppers a week, enrolment takes {2 * n / weekly:.1f} weeks. Run at least two full weeks to cover weekdays, plus 7 days of follow-up. "
            "That traffic is from peak season, so measure it again first.")
with right:
    ui.heading("Small lifts need far more shoppers", "Shoppers per group, at the settings chosen here")
    lifts = [x / 2 for x in range(4, 31)]
    charts.sample_size(lifts, [stats.n_per_arm(base, x / 100, alpha, power) for x in lifts], lift, n)

ui.gap()
missed, average = o["returned_users"] - o["recovered_users"], o["average_recovered_price"]
ui.heading("What could it be worth?", f"A scenario built on your assumption, not a forecast. {count(missed)} shoppers returned and did not buy, from six days of carts.")
left, right = st.columns(2, gap="large")
with left:
    won = st.slider("Share of them won back", 1, 15, key="pick_won", format="%d%%")
    # A change from the measured average, so 0% always gives the published figure and no rounded price enters the calculation.
    change = st.slider(f"Value of each recovered purchase, against the measured average of {money(average)}", -75, 75, step=5, key="pick_value_change", format="%+d%%")
    value = average * (1 + change / 100)
with right:
    s = stats.scenario(missed, o["recovered_users"], won / 100, value, c.CART_DAYS)
    need = s["implied_relative_lift"]
    ui.table([], [["Value of each recovered purchase", money(value)], ["Extra buyers a week", count(s["extra_buyers_per_week"])], ["Extra value a week, currency not stated", count(s["value_per_week"])], ["Relative lift this would require", pct(need, 1)]], bold=(1,))
    ui.text("A lift this large would be unusual. Do not plan on it." if need > .15 else f"This is smaller than the {lift}% lift the test above is sized to detect." if need < lift / 100
            else f"The test above is sized for a {lift}% lift, so it has a good chance of detecting this one.")

ui.gap()
ui.heading("Test plan")
ui.table([], [
    ["Who is eligible", "Returns within 7 days to a cart left unbought for at least an hour, with no similar purchase since"],
    ["Split", "50/50 by shopper, so nobody sees both versions"],
    ["Primary metric", "Share who buy a carted product, or one in the same category, within 7 days"],
    ["Guardrails", "Average order value, purchases per shopper across all products, page load time"],
    ["Analysis", "One analysis after follow-up ends. Only guardrail alarms may stop the test early"],
    ["Ship if", "The 95% interval is above zero and average order value is not down by more than 3%"],
    ["Before building", "Check whether the store already shows saved carts, and interview five shoppers about why they leave"]], left=(1,), wrap=(1,))
ui.note("<b>Main risk:</b> the reminder may only bring forward purchases that would have happened anyway. That is why purchases per shopper across all products is a guardrail.", warn=True)
ui.note("<b>The baseline is approximate.</b> It counts 7 days from the cart, while the test counts 7 days from the return visit, so the real baseline should be slightly higher. A week with no change in either group would set it.")
